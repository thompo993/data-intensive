# UK Wildfire Precition Model (WIP)
## Highligts: 
- Welcome to the thompo993 uk-wildfire-predictor
- This codebase will be able to analyse and determine areas of high wildfire risk for the UK, for the purpose of:
    - Helping with emergency response 
    - Assisting in preparedness for fire services 
    - Be aware of at risk habitats and areas which could sustain ecological damage
- this code is a work in progess, so any improvements or suggestions please raise an issue or discussion on GitHub! 
## Overview:
This code currently is able to pull data from GEE with the use of a SLURM scipt, designed for Bristols Supercomputer,. [ Blue pebble](https://www.bristol.ac.uk/acrc/high-performance-computing/hpc-documentation-and-support/). The code is able to pull tabulated `.parquet` files that contain data for 10km Grids that match the Ordanance Survey Maps of the UK. You are able to extract percentage burnt area or active fire to assist in characterising data. This data can be directly tabulated to further investigate data. Furthermore, there is a GEE key which you can assist to ensure credentials are working before moving to other scripts. 

## Scripts & Usage: 
### `verify-gee-connection.py`
This script is a good first step, firstly you should ensure to create a GEE sercvice account, and save a *secret* `.json` key to verify GEE connection. To prevent data leakage, please ensure you set your key as a global variable using: `export GEE_SERVICE_ACCOUNT_KEY='/home/your_user/keys/my-gee-key.json'`. The code gets MODIS data and looks at one images metadata to confirm GEE is actaully connecting. 

### `processor.py`
This script is the main processing step. By default it takes features from various GEE databases: 

| **Dataset** | **Band**                     | **Pixel Size (m)** | **Temporal Resolution** |
| :---------- | :--------------------------- | :----------------- | :---------------------- |
| GLDAS-2.1   | Temperature<br>Humidity      | 27830 × 27830      | 3 hours                 |
| GPM IMERG   | Rainfall                     | 11132 × 11132      | 30 minutes              |
| MERRA-2     | Wind speed<br>Wind direction | 69375 × 55000      | Hourly                  |
| FIRMS       | Active Fire                  | 1000 × 1000        | Daily                   |
| MODIS       | Burnt Area                   | 500 × 500          | Monthly                 |

The code loops through a single day of data, averaging/maxing sub day time resoltuion, and splitting into pixels matching the UK national GRID. Data is saved to parquet for compact binary storage. Usage is as follows: 
```
python src/processor.py --start <"start_date"> --end <"end_date">
```

### `plot_table_bokeh.py`
This code tabualtes all the data in paquet files. The purpose is for exploratory data analysis and to debug
python src/plot_table_bokeh.py <"data_directory"> <"output_file">



### `percent_burnt.py`
Looks through a given directory and looks up if active fire and burnt area is posotive, and determines percentages of both. Usage `python src/percent_burnt.py`. Simply reads from the "data" file by default. 