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