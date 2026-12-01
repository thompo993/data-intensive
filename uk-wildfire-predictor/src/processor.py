'''
# processor.py

## Description:
This script fetches data that is desired for processing data, and placing into a data
directory in parquet format, suitable for determing the data.

## Usage:
This script is fetched by a slurm script. individual usage would be:
python src/processor.py --start "$TARGET_DATE" --end "$END_DATE_PLUS_ONE"


## AI Attribution:
This script pseudcode was intially written by myself, adn then refined in  RedOne Gemma.
Gemma only wrote psuedocode, i wrote the final code myself.
'''

# Imports
import ee
import os 
import pandas as pd
import datetime
import argparse

# Functions
def initialize_gee():
    """
    Handles authentication using the Service Account. Ensure to set key as global variable
    """
    key_path = os.getenv('GEE_SERVICE_ACCOUNT_KEY') # determining key path
    if not key_path:
        raise EnvironmentError("GEE_SERVICE_ACCOUNT_KEY not found.") # logic to catch invalid key path

    # initlise and verify credentials 
    credentials = ee.ServiceAccountCredentials('bp-gee-data-pipeline@uk-wildfire-predictor.iam.gserviceaccount.com', 
                                                key_path,
            )
    ee.Initialize(credentials)
            
    print("Successfully initialized Earth Engine!")
    return

def get_uk_aoi() -> ee.Geometry:
    """
    Defines the Area of Interest (AOI) for the UK
    (England, Scotland, Wales and Northern Ireland).
    """
    # Setting up uk area of interest using existing gelogical boundaries
    uk_aoi = (
        ee.FeatureCollection("FAO/GAUL/2015/level1")
        .filter(ee.Filter.inList("ADM1_NAME", ["England", "Scotland", "Wales", "Northern Ireland"]))
        .geometry()
    )
    print("AOI area (km^2):", uk_aoi.area().divide(1e6).getInfo())
    # Expect ~243,000 km^2
    return uk_aoi

def compute_hourly_wind_vector(image):
        """
        Turns U and V ciomponents from NASA/GSFC/MERRA/slv/2. conducts calculations on the GEE server
        to reduce compute constraints on blue pebble

        kwargs: 
        image - image from the database 

        returns: 
        magnitude.addBands(direction) - two bands, magntiude, and direction respectively. 
        """
        # determine magnitude
        magnitude = (image.expression(
        "sqrt(u**2 + v**2)", {
            "u": image.select("U10M"),
            "v": image.select("V10M")
        })
        .rename("wind_magnitude")
        )

        # determine direction 
        direction = (image.expression(
        'atan2(v, u)', {
            'u': image.select('U10M'),
            'v': image.select('V10M')
        })
        .rename('wind_direction_rad')
        )

        # stack bands onto one image, so that when it is stacked it is magnitude and direction respectively
        return magnitude.addBands(direction).addBands(image.select(["U10M", "V10M"]))

def get_temporal_composites(geometry, time_window):
    """
    The 'Fusion' Step:
    1. Define the time filter (e.g., last 24h).
    2. Load collections (IMERG, MERRA-2, etc.).
    3. Create a composite for each (e.g., .max() or .mean()).
    4. Stack them using .addBands().

    operation: 
    This script utilises ee.Imagecollection, a built in fucntion to extract bands and 
    conduct various operations (min, max, add, multiply) reducing compute on bp, by conducting it
    server side on GEE.

    kwargs: 
    geometry: UK coastline polygon 
    time_window: (start_date, end_date) in 'YYYY-MM-DD' format

    returns: 
    stacked-image, an image with all of the desired bands
    """

    # setting up time window
    start_date, end_date = time_window

    # temperature 
    temp = (
        ee.ImageCollection("NASA/GLDAS/V021/NOAH/G025/T3H")
        .filterDate(start_date, end_date)
        .select("Tair_f_inst")
        .max()
        .subtract(273.15)
        .rename("temp_c")
    )

    # humidity 
    humidity = (ee.ImageCollection("NASA/GLDAS/V021/NOAH/G025/T3H")
        .filterDate(start_date, end_date)
        .select("Qair_f_inst")
        .min()
        .rename("humidity_q")
    )

    # rainfall 
    rainfall = (ee.ImageCollection("NASA/GPM_L3/IMERG_V07")
        .filterDate(start_date, end_date)
        .select("precipitation")
        .sum()
        .multiply(0.5) # this turns the half hourly mm/hr rate into total rainfall in mm
        .rename("precipitation_mm")
    )

    # wind vector
    wind_hourly = (
        ee.ImageCollection("NASA/GSFC/MERRA/slv/2")
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .map(compute_hourly_wind_vector) # compute wind vector uisng function
    )

    # wind magnitude
    wind_data_magnitude = wind_hourly.select("wind_magnitude").max().rename("wind_magnitude") 
    
    # wind direction
    wind_data_direction = (wind_hourly.select("V10M").mean().atan2(wind_hourly.select("U10M").mean()).rename("wind_direction_rad"))

    
    # FIRMs mosaic, put together of multiple overlapping images 

    # import the data mosaic, which takes overlapping images and puts it into one continous image
    firms_mosaic = (
    ee.ImageCollection("FIRMS")
    .filterDate(start_date, end_date)
    .filterBounds(geometry)
    .mosaic()
    )

    # active fire
    firms = (
        ee.ImageCollection("FIRMS")
        .filterDate(start_date, end_date)
        .filterBounds(geometry)
    )

    # get fire band above certain confidence level
    def to_fire(img):
        return (
            img.select("T21").gt(320) # get the brightness temperature from firms
            .And(img.select("confidence").gte(50)) # get fire where firms is confident there is a fre
            .rename("fire_active")
            .toFloat()
        )

    # set up zeros file to prevent NaN failuires
    zero = ee.Image.constant(0).toFloat().rename("fire_active")

    fire = (
        firms.map(to_fire)
        .merge(ee.ImageCollection([zero]))   
        .max()
        .unmask(0)
    )

    # get burnt area 
    month = ee.Date(start_date).getRange("month") # get the month
    doy = ee.Date(start_date).getRelative("day", "year").add(1) # get date of year (not zero indexed)

    burn_date = (
        ee.ImageCollection("MODIS/061/MCD64A1")
        .filterDate(month.start(), month.end())     # filter by month

        .select("BurnDate")
        .max()
        .unmask(0)
    )

    # filter mask 1.0 if burned before the doy, and masked if after (preventing temporal data leaking)
    burnt = burn_date.gt(0).And(burn_date.lte(doy)).toFloat().rename("burnt_area")  



    # 3. Stack all bands together  everything together
    stacked_image = (
        temp
        .addBands(humidity)
        .addBands(rainfall)
        .addBands(wind_data_magnitude)
        .addBands(wind_data_direction)
        .addBands(fire)
        .clip(geometry)
        .addBands(burnt)
        .set("system:time_start", ee.Date(start_date).millis())
    )

    return stacked_image

def extract_features(stacked_image, geometry, scale=1000):
    """ extracts spatial features (max, mean) and
        timestamps across an ee.Imagecollection (our stacked images)
        puts into 10km grids. 
    """
    # reduce data of each day to a mean and max. 
    reducer = (ee.Reducer.max()
            .combine(ee.Reducer.mean(), sharedInputs=True)
        )

    # setup grids for pixels
    grid = geometry.coveringGrid(ee.Projection("EPSG:27700"), 10_000)

    def image_to_feature(image):
        """get the image and convert it into statistics (data reduction)
        """
        stats = image.reduceRegions(
            collection=grid,
            reducer=reducer, 
            scale=scale,
        )

        # setup time stamp 
        window_start = ee.Date(image.get("system:time_start")).format("YYYY-MM-dd'T'HH:mm:ss")


        def get_pixel_centre(pixel):
            """ get the lat and long of each pixel to get a location
            """
            centre = pixel.geometry().transform("EPSG:4326", 1).centroid(1).coordinates()
            return(ee.Feature(None, pixel.toDictionary())
                   .set({"cell_id": pixel.id(),
                         "lon": centre.get(0),
                         "lat": centre.get(1),
                         "window_start": window_start
                }))
        
        return stats.map(get_pixel_centre)

    #normalise ee image
    if isinstance(stacked_image, ee.Image): 
        stacked_image = ee.ImageCollection([stacked_image])

    # map features to each pixel
    features_composite = stacked_image.map(image_to_feature).flatten() 
    info = features_composite.getInfo()

    return [f["properties"] for f in info["features"]]

def save_to_parquet(rows, base_path):
    """
    The 'Persistence' Step:
    Converts the dictionary to a DataFrame and saves as Parquet.
    saves a tmp file so corrupted jobs dont fail 
    adds a timestamp so that the file is not overlapped 

    file format: 
    date[YYYYMMDD]timestamp[YYYYMMDD]
    """

    # 1. Create DataFrame   
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("No data found from GEE, so not saving...")

    # convert start window to pandas datetime in utc time
    df["window_start"] = pd.to_datetime(df["window_start"], utc=True)
    df = df.sort_values(["window_start", "cell_id"]).reset_index(drop=True)

    # 2. Create filename
    # Source - https://stackoverflow.com/a/55022031
    day = df["window_start"].min().strftime("%Y-%m-%d")
    # date, timestamp 
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    filename = f"{base_path}dt{day}_ts{timestamp}.parquet"


    directory = os.path.dirname(filename) # get dirname
    if directory:
        os.makedirs(directory, exist_ok=True)
    
    # write temp file and then rename, so a cancelled job cant corrupt
    front = ["window_start", "cell_id", "lat", "lon"]
    cols = front + sorted(c for c in df.columns if c not in front)
    tmp = filename + ".tmp"
    df[cols].to_parquet(tmp, index=False)
    os.replace(tmp, filename)
    print(f"Saved: {filename}")

def main():
    # 2. Initialize the Argument Parser
    parser = argparse.ArgumentParser(description="Fetch wildfire features from GEE and save to Parquet.")
    
    # 3. Add arguments
    # We use '--' to make them optional flags
    parser.add_argument('--start', type=str, help="Start date in YYYY-MM-DD format")
    parser.add_argument('--end', type=str, help="End date in YYYY-MM-DD format")
    
    args = parser.parse_args()

    # 4. Setup Environment
    initialize_gee()
    uk_geom = get_uk_aoi()

    # 5. Logic to decide which time window to use
    if args.start and args.end:
        # If the user provided dates, use them
        start_date = args.start
        end_date = args.end
        print(f"Running historical mode: {start_date} to {end_date}")
    else:
        # Default behavior: The last 24 hours
        today = datetime.datetime.now(datetime.timezone.utc).date()
        start_date = (today - datetime.timedelta(days=1)).isoformat()
        end_date = today.isoformat()
        print(f"Running default mode: {start_date} to {end_date}")

    # 6. Pass the chosen dates into your existing logic
    time_window = (start_date, end_date)
    
    # Note: Your current get_temporal_composites accepts (geometry, time_window)
    # which is exactly what we need.
    composite = get_temporal_composites(geometry=uk_geom, time_window=time_window)

    features = extract_features(composite, uk_geom)

    save_to_parquet(features, "data/")
    
if __name__ == "__main__":
    main()
