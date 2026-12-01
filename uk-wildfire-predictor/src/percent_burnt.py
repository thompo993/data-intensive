# imports
import glob, pandas as pd
# concatanate all parquet files in the data 
df = pd.concat((pd.read_parquet(f) for f in glob.glob("data/*.parquet")), ignore_index=True)

# loop through df to find percentage of burnt area and active fire
for label, col in [("Active fire", "fire_active_max"), ("Burnt area", "burnt_area_max")]:
    mask = df[col] > 0
    print(f"{label:11s}: {mask.mean():.3%} of cell-days | {df.loc[mask, 'window_start'].dt.date.nunique()} days")