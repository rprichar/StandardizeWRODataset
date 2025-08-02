import arcpy
from arcpy.ia import *
import math
import os
import random
import re
import string


arcpy.env.overwriteOutput = True
arcpy.env.parallelProcessingFactor = "90%"
arcpy.env.parallelProcessingFactor = "0%"

def remove_special_characters(input_string):
    # Define the pattern to match special characters
    pattern = r'[^a-zA-Z0-9\s]'
    
    # Replace special characters with an empty string
    clean_string = re.sub(pattern, '', input_string)
    
    return clean_string

def generate_random_alphanumeric_string(length):
  """Generates a random alphanumeric string of the specified length.

  Args:
    length: The length of the string to generate.

  Returns:
    A random alphanumeric string.
  """
  characters = string.ascii_letters + string.digits
  return ''.join(random.choice(characters) for _ in range(length))

def make_dir(dir):
    if not os.path.exists(dir):
        os.mkdir(dir)
        arcpy.AddMessage(f"Created a directory: {dir}")

def project_raster_retry(in_raster, out_raster, out_coor_system, resampling_type, initial_cell_size, in_coor_system, max_attempts):

    x = initial_cell_size
    attempts = 0
    
    while attempts < max_attempts:
        try:
            arcpy.management.ProjectRaster(
                in_raster=in_raster,
                out_raster=out_raster,
                out_coor_system=out_coor_system,
                resampling_type=resampling_type,
                cell_size=f"{x} {x}",
                in_coor_system=in_coor_system
            )
        
        except arcpy.ExecuteError as e:
            arcpy.AddMessage(f"Project raster failed with size {x}: {e}")
            x *= 2

        else:
            return True #f"Project raster successful with size {x}"
    return False #f"Maximum number of reproject attempts reached without success for {os.path.basename(in_raster)}"

def project_raster_retry(in_raster, out_raster, out_coor_system, resampling_type, initial_cell_width, initial_cell_height, in_coor_system, max_attempts):
    
    width = initial_cell_width
    height = initial_cell_height
    attempts = 0
    
    while attempts < max_attempts:
        try:
            arcpy.management.ProjectRaster(
                in_raster=in_raster,
                out_raster=out_raster,
                out_coor_system=out_coor_system,
                resampling_type=resampling_type,
                cell_size=f"{width} {height}",
                in_coor_system=in_coor_system
            )
        
        except arcpy.ExecuteError as e:
            arcpy.AddMessage(f"Project raster failed with size {width}x{height}: {e}")
            # Optionally, you can choose to double both width and height
            width *= 2
            height *= 2
            attempts += 1
        
        else:
            return True  # Project raster successful with size {width}x{height}
    
    return False

def resample_raster_retry(in_raster, out_raster, resampling_type, initial_cell_width, initial_cell_height, max_attempts):

    width = initial_cell_width
    height = initial_cell_height

    attempts = 0
    
    while attempts < max_attempts:
        try:
            arcpy.management.Resample(
                in_raster=in_raster,
                out_raster=out_raster,
                cell_size=f"{width} {height}",
                resampling_type=resampling_type
            )

        except arcpy.ExecuteError as e:
            arcpy.AddMessage(f"Project raster failed with size {width}x{height}: {e}")
            width *= 2
            height *= 2
            attempts += 1

        else:
            return True #f"Resample raster successful with size {x}"
    
    return False #f"Maximum number of resample attempts reached without success for {os.path.basename(in_raster)}"

def walk_dir_return_raster_desc(in_dir):
    raster_desc_list = []        
    for dirpath, dirnames, filenames in arcpy.da.Walk(in_dir, datatype="RasterDataset"):
        for filename in filenames:
            raster_path = os.path.join(dirpath, filename)
            desc = arcpy.Describe(raster_path)
            if desc.dataType == "RasterDataset":
                raster_desc_list.append({
                    "path": raster_path,
                    "cell_height": desc.meanCellHeight,
                    "cell_width": desc.meanCellWidth,
                    "cell_size": desc.meanCellHeight * desc.meanCellWidth,
                    "spatial_ref_unit": desc.spatialReference.linearUnitName,
                    "spatial_ref_name": desc.spatialReference.name
                })
    return raster_desc_list

# https://pro.arcgis.com/en/pro-app/latest/arcpy/geoprocessing_and_python/a-template-for-python-toolboxes.htm

class Toolbox(object):
    def __init__(self):
        """Define the toolbox (the name of the toolbox is the name of the
        .pyt file)."""
        self.label = "Toolbox"
        self.alias = ""

        # List of tool classes associated with this toolbox
        self.tools = [standardizeWRORasterDatasets]
	
class standardizeWRORasterDatasets(object):
    def __init__(self):
        self.label = "standardizeWRORasterDatasets"
        self.description = "Standardize Weighted Raster Overlay (WRO) Raster Datasets"
        self.canRunInBackground = False

    def getParameterInfo(self):

        param_in_dir = arcpy.Parameter(
            displayName="Folder or .gdb with rasters",
            name="in_workspace",
            datatype="DEWorkspace",
            parameterType="Optional",
            direction="Input")

        param_standardize_to_ras = arcpy.Parameter(
            displayName="Standardize to a single raster? (If yes, other standarization selections can remain unused)",
            name="standardize_to_ras",
            datatype="GPBoolean",
            parameterType="Optional",
            direction="Input"
        )

        param_raster_to_standardize_to = arcpy.Parameter(
            displayName="Select standard raster:",
            name="in_rasterdataset",
            datatype=["GPRasterLayer", "DERasterDataset"],
            parameterType="Optional",
            direction="Input")

        param_standardize_to_fineCoarse = arcpy.Parameter(
            displayName="Standardize to most coarse or fine raster in dataset (rather than using a standard raster)",
            name="standardize_to_fineCoarse",
            datatype="GPBoolean",
            parameterType="Optional",
            direction="Input"
        )

        param_fineCoarse_to_standardize_to = arcpy.Parameter(
            displayName="Select from list:",
            name="standardize_to_fineCoarse_str",
            datatype="GPString",
            parameterType="Optional",
            direction="Input"
        )
        param_fineCoarse_to_standardize_to.filter.list = ["Finest","Coarsest"]

        param_spatial_ref_available = arcpy.Parameter(
            displayName="Standardize to a spatial refrence (if not the spatial reference of the standard raster will be used)",
            name="spatial_ref_available",
            datatype="GPBoolean",
            parameterType="Optional",
            direction="Input"
        )

        param_spatial_ref = arcpy.Parameter(
            displayName="Spatial Reference",
            name="spatial_reference",
            datatype="GPSpatialReference",
            parameterType="Optional",
            direction="Input")

        param_mask_available = arcpy.Parameter(
            displayName="Mask by a feature class (if not the standard raster will be used)",
            name="mask_available",
            datatype="GPBoolean",
            parameterType="Optional",
            direction="Input"
        )

        param_mask = arcpy.Parameter(
            displayName="Input Mask",
            name="in_mask",
            datatype=["GPFeatureLayer", "DEFeatureClass"],
            parameterType="Optional",
            direction="Input")


        params = [param_in_dir, #0
                  param_standardize_to_ras, #1
                  param_raster_to_standardize_to, #2
                  param_standardize_to_fineCoarse, #3
                  param_fineCoarse_to_standardize_to, #4
                  param_spatial_ref_available, #5
                  param_spatial_ref, #6
                  param_mask_available, #7
                  param_mask, #8
                  ]

        return params

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):

        if parameters[1].value == True:
            parameters[2].enabled = True
            parameters[3].enabled = False
            parameters[4].enabled = False
            parameters[5].enabled = False
            parameters[6].enabled = False
        else:
            parameters[2].enabled = False   

        if parameters[3].value == True:
            parameters[4].enabled = True
            parameters[1].enabled = False
            parameters[2].enabled = False
        else:
            parameters[6].enabled = False 

        if parameters[5].value == True:
            parameters[6].enabled = True
            parameters[1].enabled = False
            parameters[2].enabled = False
        else:
            parameters[6].enabled = False            

        if parameters[7].value == True:
            parameters[8].enabled = True
        else:
            parameters[8].enabled = False  

        return

    def updateMessages(self, parameters):

        return

    def execute(self, parameters, messages):
        """The source code of the tool."""

        failed_to_reproj = []
        failed_to_resample = []

        # Create an empty list to stare the temporary directories created
        temp_dir_list = []

        MAX_RETRIES = 2

        # Define the raster directory or gdb
        param_in_dir = r''+parameters[0].valueAsText

        ####### Identify the Standard Raster and Spatial Reference #######        
        # Identify the standard raster
        if parameters[1].value == True:
                    in_ras = r''+parameters[2].valueAsText
                    description = arcpy.Describe(in_ras)
                    standard_raster = description.catalogPath
        else:
            raster_list = walk_dir_return_raster_desc(param_in_dir)
            param_fineCoarse_to_standardize_to = parameters[4].valueAsText
            # Find the raster with the smallest cell size
            if param_fineCoarse_to_standardize_to == "Finest":
                standard_raster = min(raster_list, key=lambda x: x["cell_size"])
                standard_raster = standard_raster["path"]
            elif param_fineCoarse_to_standardize_to == "Coarsest":
                standard_raster = max(raster_list, key=lambda x: x["cell_size"])
                standard_raster = standard_raster["path"]
            arcpy.AddMessage(f"Will standardize to {standard_raster}")            

        # Identify the spatial reference
        if parameters[5].value == True:
            spatial_ref = arcpy.SpatialReference()
            spatial_ref.loadFromString(parameters[6].valueAsText)
        else:
            desc = arcpy.Describe(standard_raster)
            #spatial_ref = arcpy.SpatialReference(standard_raster)
            spatial_ref = desc.spatialReference
            arcpy.AddMessage(f"Will standardize to {spatial_ref.name}")  

        ####### Begin the workflow #######               
        # Walk the input dir
        raster_list = walk_dir_return_raster_desc(param_in_dir)
        # Gather attributes about standard raster
        standard_raster = [raster for raster in raster_list if raster["path"] == standard_raster]
        standard_raster = {key: value for key, value in standard_raster[0].items()}

        # Gather the full path to the mask
        if parameters[7].value == True:
            param_mask = parameters[8].valueAsText
            description = arcpy.Describe(param_mask)
            param_mask = description.catalogPath
        else:
            param_mask = standard_raster["path"]

        # Identify rasters with a different spatial reference
        raster_list = walk_dir_return_raster_desc(param_in_dir)
        different_spatial_ref_rasters = [raster for raster in raster_list if raster["spatial_ref_name"] != spatial_ref.name]
        same_spatial_ref_rasters = [raster for raster in raster_list if raster["spatial_ref_name"] == spatial_ref.name]
        # Reproject rasters if necessary
        if len(different_spatial_ref_rasters) > 0:
            tempReprocessDir = os.path.join(os.path.dirname(param_in_dir),f'baseReproject_{generate_random_alphanumeric_string(5)}')
            make_dir(tempReprocessDir)
            temp_dir_list.append(tempReprocessDir)
            for different_spatial_ref_raster in different_spatial_ref_rasters:
                in_raster = different_spatial_ref_raster['path']
                out_raster = os.path.join(tempReprocessDir, f"{os.path.splitext(os.path.basename(in_raster))[0]}.tif") 
                arcpy.management.ProjectRaster(in_raster, 
                                            out_raster, 
                                            spatial_ref)
            # Walk raster dir list
            reprojected_raster_list = walk_dir_return_raster_desc(tempReprocessDir)

        # Combine the lists with the same spatial resolution
        unified_spatial_ref_rasters = same_spatial_ref_rasters + reprojected_raster_list

        # # Identify different cell size rasters
        # Identify same spatial reference
        different_cell_size_rasters_to_proc = [raster for raster in unified_spatial_ref_rasters if raster["spatial_ref_name"] == standard_raster["spatial_ref_name"] and raster["cell_size"] != standard_raster["cell_size"]]
        # Copy rasters with matching spatial reference and cell size
        same_cell_size_spat_ref_rasters_to_copy = [raster for raster in unified_spatial_ref_rasters if raster["spatial_ref_name"] == standard_raster["spatial_ref_name"] and raster["cell_size"] == standard_raster["cell_size"]]

        # If there are any rasters with a different cell size resample them
        if len(different_cell_size_rasters_to_proc) > 0:
            tempReprocessDir = os.path.join(os.path.dirname(param_in_dir),f'tempResample_{generate_random_alphanumeric_string(5)}')
            make_dir(tempReprocessDir)
            temp_dir_list.append(tempReprocessDir)
            for different_cell_size_raster in different_cell_size_rasters_to_proc:
                in_raster = different_cell_size_raster['path']
                out_raster = os.path.join(tempReprocessDir, f"{os.path.basename(in_raster)}") 
                resample_flag = resample_raster_retry(in_raster, out_raster, "BILINEAR", standard_raster['cell_width'], standard_raster['cell_height'], MAX_RETRIES)
                if resample_flag == True:
                    arcpy.AddMessage(f"Resampled {in_raster} to {out_raster}")
                else:
                    failed_to_resample.append(in_raster)
                    arcpy.AddMessage(f"Failed to resample {in_raster} after [{MAX_RETRIES}] retries")            

            attempts_made = 0
            while attempts_made < MAX_RETRIES:
                all_files_fixed = True
                temporary_resampled_raster_list = walk_dir_return_raster_desc(tempReprocessDir)
                temp_dir_list.append(tempReprocessDir)
                
                different_cell_size_rasters_to_proc = [raster for raster in temporary_resampled_raster_list if int(raster["cell_size"]) != int(standard_raster["cell_size"])]
                same_cell_size_rasters_to_copy = [raster for raster in temporary_resampled_raster_list if int(raster["cell_size"]) == int(standard_raster["cell_size"])]
                
                if len(different_cell_size_rasters_to_proc) > 0:
                    arcpy.AddMessage(f'Need to resample: {tempReprocessDir}')
                    tempReprocessDir = os.path.join(os.path.dirname(param_in_dir), f'tempResample_{generate_random_alphanumeric_string(5)}')
                    make_dir(tempReprocessDir)
                    temp_dir_list.append(tempReprocessDir)
                    
                    for different_cell_size_raster in different_cell_size_rasters_to_proc:
                        in_raster = different_cell_size_raster['path']
                        out_raster = os.path.join(tempReprocessDir, f"{os.path.basename(in_raster)}")
                        resample_flag = resample_raster_retry(in_raster, out_raster, "BILINEAR", standard_raster['cell_width'], standard_raster['cell_height'], MAX_RETRIES)
                        
                        if resample_flag:
                            arcpy.AddMessage(f"Resampled {in_raster} to {out_raster}")
                        else:
                            failed_to_resample.append(in_raster)
                            arcpy.AddMessage(f"Failed to resample {in_raster} after [{MAX_RETRIES}] retries")
                    
                    for same_cell_size_raster in same_cell_size_rasters_to_copy:
                        in_raster = same_cell_size_raster['path']
                        out_raster = os.path.join(tempReprocessDir, f"{os.path.splitext(os.path.basename(in_raster))[0][:9]}.tif")
                        arcpy.management.CopyRaster(in_raster, out_raster)
                        arcpy.AddMessage(f"Copied {in_raster} to {out_raster}")
                    
                    all_files_fixed = False
                
                if all_files_fixed:
                    arcpy.AddMessage("All files are reprojected.")
                    break   
                attempts_made += 1

        # Copy the files that do not need to be resampled or reprojected
        for same_cell_size_spat_ref_raster in same_cell_size_spat_ref_rasters_to_copy:
            in_raster = same_cell_size_spat_ref_raster['path']
            out_raster = os.path.join(tempReprocessDir, f"{os.path.splitext(os.path.basename(in_raster))[0]}.tif")
            try: 
                arcpy.management.CopyRaster(in_raster, 
                                            out_raster)
                arcpy.AddMessage(f"Copied {in_raster} to {out_raster}")
            except:
                pass

        # Write out the unified rasters
        final_copy_raster_list = walk_dir_return_raster_desc(tempReprocessDir)
        outputDir = os.path.join(os.path.dirname(param_in_dir),f'UnifiedRasters')
        make_dir(outputDir)
        for raster in final_copy_raster_list:
                    in_raster = raster['path']
                    out_raster = os.path.join(outputDir, f"{os.path.splitext(os.path.basename(in_raster))[0]}.tif")
                    arcpy.sa.ExtractByMask(in_raster, param_mask).save(out_raster)
                    arcpy.AddMessage(f"Extracted {in_raster} by {param_mask} to {out_raster}")
                    out_raster_desc = arcpy.Describe(out_raster)
                    if int(out_raster_desc.width * 0.01)<1:
                        x_skip_factor = 1
                    else:
                        x_skip_factor = int(out_raster_desc.width * 0.01)
                    if int(out_raster_desc.height * 0.01)<1:
                        y_skip_factor = 1
                    else:
                        y_skip_factor = int(out_raster_desc.width * 0.01)
                    arcpy.management.CalculateStatistics(out_raster,
                                                            x_skip_factor,
                                                            y_skip_factor)
                    arcpy.AddMessage(f"Calculated statistics for {out_raster}")
                    
        temp_dir_list = list(set(temp_dir_list))
        arcpy.management.Delete(temp_dir_list)
        arcpy.AddMessage(f'Deleted temporary files {temp_dir_list}')

        failed_to_reproj = list(set(failed_to_reproj))
        if len(failed_to_reproj)>0:
            arcpy.AddMessage(f'There are [{len(failed_to_reproj)}] rasters that failed to reproject and need manual inspection. {failed_to_reproj}')

        failed_to_resample = list(set(failed_to_resample))
        if len(failed_to_resample)>0:
            arcpy.AddMessage(f'There are [{len(failed_to_resample)}] rasters that failed to resample and need manual inspection. {failed_to_resample}')

        arcpy.AddMessage(f'Processing complete and unifed rasters are located at {outputDir}')