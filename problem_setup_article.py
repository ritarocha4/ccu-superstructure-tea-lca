"""problem_setup_article.py
Configuration hub: optimization variables, bounds, MIDACO settings, objectives
(TEA + LCA) and constraints. Run this file to start the optimization.
"""
import math 
from ccu_tailor.DBHandler import DBHandler
from ccu_tailor.TEAmain import TEA
from ccu_tailor.Equipment import Equipment
from ccu_tailor.Stream import Stream
from ccu_tailor.Utility import Utility
from ccu_tailor.Catalyst import Catalyst
import olca_ipc as ipc
from lca_engine_article import calculate_product_system_single_score


# =============================================================================
# 1. PATHS & SIMULATION FILES
# =============================================================================
# Aspen Plus starting file. Use "new_[0,0].bkp", "new_[0,1].bkp" or "new_[1,0].bkp"
WORKING_FILE = "new_[0,1].bkp"
SIM_FOLDER_NAME = "simulations"   # folder next to this script


# =============================================================================
# 2. OPTIMIZATION PROBLEM DIMENSIONS
# =============================================================================
# Specify how many of each variable type you are using
N_CONT = 6  # Continuous variables 
N_ORD  = 2  # Integer/Discrete variables 
N_CAT  = 0  # Categorical variables

N_OBJ  = 2  # Number of objectives
N_EQ   = 0  # Number of equality constraints
N_INEQ = 3 # Number of inequality constraints


# =============================================================================
# 3. RECYCLE INITIAL GUESS MEMORY & ASPEN INPUT MAPPING
# =============================================================================

RECYCLE_MEMORY = {"TEMP": 144, "PRES": 150.0,
                  "FLOWS": {"METOH": 1066,"H2O": 0.52, "DMC": 96, "EC": 0,"MEG": 0, "CO2":0.55, "EO": 0.58}}


def map_inputs_to_aspen(sim_object, ihRoot, strBlocks, x_cont, y_ord):

    def safe_set_node(ihRoot, path, value):
        node = ihRoot.FindNode(path)
        if node is not None:
            node.Value = value
        else:
            print(f"Warning: Node not found at path: {path}")

    # Define Decision Blocks 
    DP1 = "DP1"
    DP2 = "DP2"
    H102 = "H102" #HEx for the entry in first column
    H103 = "H103" #HEx for the entry in second column
    H101 = "H101" #HEx for the MEG reactor
    H115 = "H115" #HEx for the EC column
    PURGEMETOH = "SPLIT3"
    PURGEEC = "SPLIT4"
    
    strBlocks = '\\Data\\Blocks\\'
    strStreams = '\\Data\\Streams\\'

    # Map Continuous Variables
    Input_ValueH102 = strBlocks + H102 + "\\Input\\"
    Input_ValueH103 = strBlocks + H103 + "\\Input\\"
    Input_ValueH101 = strBlocks + H101 + "\\Input\\"
    Input_ValueH115 = strBlocks + H115 + "\\Input\\"
    Input_ValuePurgeMETOH = strBlocks + PURGEMETOH + "\\Input\\"
    Input_ValuePurgeEC = strBlocks + PURGEEC + "\\Input\\"

    safe_set_node(ihRoot, Input_ValueH102 + "TEMP", x_cont[0])
    safe_set_node(ihRoot, Input_ValueH103 + "TEMP", x_cont[1])
    safe_set_node(ihRoot, Input_ValueH101 + "TEMP", x_cont[2])
    safe_set_node(ihRoot, Input_ValueH115 + "TEMP", x_cont[3])
    safe_set_node(ihRoot, Input_ValuePurgeEC + "FRAC\\PURGE2", x_cont[4])
    safe_set_node(ihRoot, Input_ValuePurgeMETOH + "FRAC\\PURGE1", x_cont[5])

    # Map Discrete Variables
    epsilon = 1e-4
    
    choice_dp1 = int(round(y_ord[0]))
    choice_dp2 = int(round(y_ord[1]))

    mixer_name = "MX2"          # The mixer where the dummy feeds
    mixer_port = "F(IN)"        # The inlet port name for the block
    recycle_stream = "METOH-R2"  
    dummy_stream = "DUMMYFD"    # For the [1, 0], [1,1] or [0,0] case

    for strm in [recycle_stream, dummy_stream]:
        try:
            sim_object.StreamDisconnect(mixer_name, strm, mixer_port)
        except:
            pass  # Ignore if it wasn't connected

    # Delete dummy streams if they exist so they don't hold residual hold-up
    for strm in [dummy_stream]:
        try:
            sim_object.StreamDelete(strm)
        except:
            pass # Ignore if it wasn't connected


    # CASE A: Recycle state [0, 1]
    if choice_dp1 == 0 and choice_dp2 == 1:
        try:
            # Connect only the recycle stream
        #
            sim_object.StreamConnect(mixer_name, recycle_stream, mixer_port)

            # SEED THE RECYCLE STREAM WITH INITIAL GUESS
            # (Provides realistic compositions so DC102 doesn't starve on Iteration 1)
            ihRoot.FindNode(f"{strStreams}{recycle_stream}\\Input\\TEMP\\MIXED").Value = RECYCLE_MEMORY["TEMP"]
            ihRoot.FindNode(f"{strStreams}{recycle_stream}\\Input\\PRES\\MIXED").Value = RECYCLE_MEMORY["PRES"]
            
            for comp, flow_val in RECYCLE_MEMORY["FLOWS"].items():
                node_path = f"{strStreams}{recycle_stream}\\Input\\FLOW\\MIXED\\{comp}"
                ihRoot.FindNode(node_path).Value = flow_val

        except Exception as e:
            print(f"Error during [0, 1] warm-start seeding: {e}")

    # CASE B: Dummy State 1 -> [1, 0] or [1, 1]
    elif choice_dp1 == 1:
        try:
            sim_object.StreamPlace(dummy_stream, "MATERIAL")
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\TEMP\\MIXED").Value = 144
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\PRES\\MIXED").Value = 150
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\METOH").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\H2O").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\DMC").Value = 0.0001
            
            sim_object.StreamConnect(mixer_name, dummy_stream, mixer_port)
        except Exception as e:
            print(f"Error connecting {dummy_stream}: {e}")

    # CASE C: Dummy State 2 -> [0, 0]
    elif choice_dp1 == 0 and choice_dp2 == 0:
        try:
            sim_object.StreamPlace(dummy_stream, "MATERIAL")
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\TEMP\\MIXED").Value = 144
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\PRES\\MIXED").Value = 150
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\METOH").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\H2O").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\DMC").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\CO2").Value = 0.0001
            ihRoot.FindNode(f"{strStreams}{dummy_stream}\\Input\\FLOW\\MIXED\\EO").Value = 0.0001
            
            sim_object.StreamConnect(mixer_name, dummy_stream, mixer_port)
        except Exception as e:
            print(f"Error connecting {dummy_stream}: {e}")


    # Warning: The stream you're defining the split fraction for needs to be the one already defined in the Aspen flowsheet. Otherwise, Aspen will throw an error.
    
    # -------------------------------------------------------------------------
    # Handle First Splitter (DP1) Specifications
    # -------------------------------------------------------------------------
    if choice_dp1 == 1:
        ihRoot.FindNode(strBlocks + DP1 + "\\Input\\FRAC\\EC").Value = 1 - epsilon
    else:
        ihRoot.FindNode(strBlocks + DP1 + "\\Input\\FRAC\\EC").Value = epsilon

    # -------------------------------------------------------------------------
    # Handle Second Splitter (DP2) Specifications
    # -------------------------------------------------------------------------
    if choice_dp1 == 1:
        # Starved. Applying stable split fraction to avoid Aspen convergence issues. 
        ihRoot.FindNode(strBlocks + DP2 + "\\Input\\FRAC\\FP104").Value = 0.5
    else:
        if choice_dp2 == 1:
            ihRoot.FindNode(strBlocks + DP2 + "\\Input\\FRAC\\FP104").Value = 1 - epsilon
        else:
            ihRoot.FindNode(strBlocks + DP2 + "\\Input\\FRAC\\FP104").Value = epsilon



# =============================================================================
# 4. VARIABLE BOUNDS & MIDACO PARAMETERS
# =============================================================================
# Order: [Continuous Variables..., Integer Variables...]

LOWER_BOUNDS = [110, 120, 140, 95, 0.05, 0.05, 0, 0]   # [Min x, Min y]
UPPER_BOUNDS = [165, 190, 160, 165, 0.1, 0.1, 1, 1]  # [Max x, Max y]

# For more advanced tuning, go to midaco_solver.py. 
# For information about the variables, see the MIDACO manual.

# Hard Stopping Criteria
MAX_EVAL = 2500      # Stop after this many total Aspen simulations
MAX_TIME = 3600*3       # Stop after this many seconds

# Printing and Saving Choices
PRINT_EVAL = 3           # Print progress to console every X iterations
SAVE_TO_FILE = 10000000  # 1 = Save summary to midaco_history.txt files, 0 = No, > 1, saves that number of log in the MIDACO_HISTORY.txt file

# Advanced Tuning Parameters (Leave 0.0 for MIDACO auto-tuning)
ACCURACY = 0.001     # param1: Desired constraint tolerance (e.g., 0.001)
FSTOP = 0.0          # param3: Stop if objective reaches this specific target value
FOCUS = 0.0          # param6: Optimization focus (-100 to +100). Higher = local search around current best
ANTS = 500           # param7: Number of ants (population size). 0.0 lets MIDACO pick
KERNEL = 10        
SEED = 10            # param2: 
EVALSTOP = 500       # param5: For example: If EVALSTOP=999 is set, than MIDACO will perform its optimization search until 999 consecutive function evaluation did not further improve the current solution.
BALANCE = 0.0        # param12: 


# =============================================================================
# 5. OBJECTIVE & CONSTRAINTS EVALUATION
# =============================================================================
def get_outputs_from_aspen(sim_object, ihRoot, strBlocks, x_cont, y_ord):
    dbh = DBHandler()
    tea = TEA(dbh)

    
    print("\n" + "="*50)
    print("   EXTRACTING DETAILED DATA FROM ASPEN FOR TEA")
    print("="*50)
    
    choice_dp1 = int(round(y_ord[0]))
    choice_dp2 = int(round(y_ord[1]))
    
    print("DP1 Choice: ", choice_dp1, "DP2 Choice: ", choice_dp2)
    print(f"Continuous Variables: Temp MEG Column: {x_cont[0]:.2f}, Temp DMC Column: {x_cont[1]:.2f}, Temp MEG-REACT: {x_cont[2]:.2f}, Temp EC Column: {x_cont[3]:.2f}")
    print (f"Purge Fractions: CO2 Purge = {x_cont[4]:.2f}, Methanol Purge = {x_cont[5]:.2f}")
    # Node Helper Function
    def safe_get_node(path):
        try:
            val = ihRoot.FindNode(path).Value
            return float(val) if val is not None else 0.0
        except Exception:
            return 0.0

    # -------------------------------------------------------------------------
    # 1. MASS FLOWS, SALES AND RAW MATERIAL COSTS
    # -------------------------------------------------------------------------
    stream_names = ["EO", "CO2", "METOH", "EC", "DMC", "MEG", "DMCMET-S"]
    streams = {}

    dmc_met_val = safe_get_node("\\Data\\Streams\\DMCMET-S\\Output\\MASSFRAC\\MIXED\\METOH")
    DMCMET_xmet = dmc_met_val if dmc_met_val is not None else 0.0

    for name in stream_names:
        path = f"\\Data\\Streams\\{name}\\Output\\MASSFLMX\\MIXED"
        streams[name] = safe_get_node(path)

    # 1. Mass Flows & TEA Streams
    stream_co2 = Stream(TEAInstance=tea, StreamName="CO2", StreamType="Feed", 
                        UnitBasis="Mass", FlowRate=streams["CO2"], FlowRateUnitString="kg/hr", UnitPrice=0, UnitPriceUnitString="$/tonne")
    stream_eo = Stream(TEAInstance=tea, StreamName="EO", StreamType="Feed", 
                       UnitBasis="Mass", FlowRate=streams["EO"], FlowRateUnitString="kg/hr", UnitPrice=1304.51, UnitPriceUnitString="$/tonne")
    stream_metoh = Stream(TEAInstance=tea, StreamName="METOH", StreamType="Feed", 
                          UnitBasis="Mass", FlowRate=streams["METOH"], FlowRateUnitString="kg/hr", UnitPrice=370.00, UnitPriceUnitString="$/tonne")
    stream_ec = Stream(TEAInstance=tea, StreamName="EC", StreamType="Product", 
                        UnitBasis="Mass", FlowRate=streams["EC"], FlowRateUnitString="kg/hr", UnitPrice=1047.00, UnitPriceUnitString="$/tonne")
    stream_meg = Stream(TEAInstance=tea, StreamName="MEG", StreamType="Product", 
                        UnitBasis="Mass", FlowRate=streams["MEG"], FlowRateUnitString="kg/hr", UnitPrice=930.50, UnitPriceUnitString="$/tonne")
    stream_dmc = Stream(TEAInstance=tea, StreamName="DMC", StreamType="Product", 
                         UnitBasis="Mass", FlowRate=streams["DMC"], FlowRateUnitString="kg/hr", UnitPrice=983.00, UnitPriceUnitString="$/tonne")
    dmc_met_price = (550.00 * DMCMET_xmet + 983.00 * (1 - DMCMET_xmet)) * 0.4
    stream_dmc_metoh = Stream(TEAInstance=tea, StreamName="DMCMET-S", StreamType="Product", 
                              UnitBasis="Mass", FlowRate=streams["DMCMET-S"], FlowRateUnitString="kg/hr", UnitPrice=dmc_met_price, UnitPriceUnitString="$/tonne")


    # 2. Utilities
    blocks_by_utility = {
        "ELEC":  ["P101","P102","P103","P104","P105","P110","P106","P107","P108","P109","P111","P112","P113","C101","C102","C103","C104","C105","C106","C107","C108","C109"],
        "COOLW": ["H105", "H106", "H107", "H108", "H109", "H110", "H111", "H112", "H113", "H114", "DC100", "DC101", "DC102", "EC-REACT"],
        "MPS":   ["H101", "H102", "H115"],
        "HPS":   ["H103", "DC100", "DC101", "DC102"],
        "LPS":   ["H104"]}

    utility_totals = {}
    for util_name, block_list in blocks_by_utility.items():
        total = 0

        for block in block_list:
            path = f"\\Data\\Utilities\\{util_name}\\Output\\UTL_USAGE\\{block}"
            value = safe_get_node(path)
            if value is not None:
                total += value
        utility_totals[util_name] = total

    block_per_process_lca = {"Ethylene Carbonate Production (Custom)": ["EC-REACT", "DC100", "C101", "C102", "C103", "C104", "C105", "C106", "C107", "C108", "C109", "P101", "P106", "P107", "P108", "P109", "P110", "P111", "P112", "P113", "H104", "H105", "H106", "H107", "H108", "H109", "H112", "H113", "H114", "H115"],
                             "Transesterification of EC and Green Methanol - Full": ["P102", "P103", "H101", "H102", "DC101", "P104", "H103", "P105", "DC102", "H110", "H111"],
                             "Transesterification of EC and Green Methanol - Only MEG": ["P102", "P103", "H101", "H102", "DC101", "P104", "H103", "P105", "DC102", "H110", "H111"]}
 

    def calculate_process_utilities(
    block_per_process_lca=block_per_process_lca, 
    blocks_by_utility=blocks_by_utility, 
    safe_get_node_func=safe_get_node):
        """
        Sums duty amounts (electricity and steam in MJ/h) per LCA process from Aspen nodes,
        adds manual energy duties for outside distillation to Route 3, and normalizes
        all duties by process-specific reference stream mass flow rates (kg/h).
        """
        utility_category_map = {
            "ELEC": "electricity",
            "MPS":  "steam",
            "HPS":  "steam",
            "LPS":  "steam"
        }

        # Stream paths for reference mass flows (kg/h)
        ref_flow_paths = {
            "Ethylene Carbonate Production (Custom)": 
                "\\Data\\Streams\\WDC100\\Output\\MASSFLOW\\MIXED",
                
            "Transesterification of EC and Green Methanol - Full": 
                "\\Data\\Streams\\DMC\\Output\\MASSFLMX\\MIXED",
                
            "Transesterification of EC and Green Methanol - Only MEG": 
                "\\Data\\Streams\\DMCMET-S\\Output\\MASSFLOW\\MIXED\\DMC"
        }

        raw_duties_mj_h = {}

        # STEP 1: Compute normal raw total energy duties (MJ/h) from Aspen
        for process_name, process_blocks in block_per_process_lca.items():
            electricity_total = 0.0
            steam_total = 0.0

            for util_name, util_blocks in blocks_by_utility.items():
                category = utility_category_map.get(util_name)
                if not category:
                    continue

                relevant_blocks = set(process_blocks).intersection(util_blocks)

                for block in relevant_blocks:
                    node_path = f"\\Data\\Utilities\\{util_name}\\Output\\UTL_DUTY\\{block}"
                    duty = abs(safe_get_node_func(node_path))

                    if category == "electricity":
                        electricity_total += duty * 4.184 * 1e3  # Gcal/h to MJ/h
                    elif category == "steam":
                        steam_total += duty * 4.184 * 1e3        # Gcal/h to MJ/h

            raw_duties_mj_h[process_name] = {
                "electricity": electricity_total,
                "steam": steam_total
            }


        # STEP 2: Normalize energy duties by process-specific product mass flow (MJ/kg)
        process_totals = {}

        for process_name, flow_path in ref_flow_paths.items():
            duties = raw_duties_mj_h.get(process_name, {"electricity": 0.0, "steam": 0.0})
            mass_flow = safe_get_node_func(flow_path) if flow_path else 0.0

            if mass_flow > 1e-6:
                elec_per_mass = duties["electricity"] / mass_flow
                steam_per_mass = duties["steam"] / mass_flow
            else:
                elec_per_mass = 0.0
                steam_per_mass = 0.0

            process_totals[process_name] = {
                "electricity": elec_per_mass,
                "steam": steam_per_mass
            }

        return process_totals


    u_coolw = Utility(TEAInstance=tea, UtilityName="COOLW", UnitBasis="Mass",   UtilityUsage=utility_totals["COOLW"], UtilityUsageUnitString="kg/hr",  
                      UnitPrice=0.07,  UnitPriceUnitString="$/tonne")
    u_elec  = Utility(TEAInstance=tea, UtilityName="ELEC",  UnitBasis="Energy", UtilityUsage=utility_totals["ELEC"],  UtilityUsageUnitString="kW",     
                      UnitPrice=0.15, UnitPriceUnitString="$/kWhr")
    u_hps   = Utility(TEAInstance=tea, UtilityName="HPS",   UnitBasis="Mass",   UtilityUsage=utility_totals["HPS"],   UtilityUsageUnitString="kg/hr",  
                      UnitPrice=100,   UnitPriceUnitString="$/tonne")
    u_mps   = Utility(TEAInstance=tea, UtilityName="MPS",   UnitBasis="Mass",   UtilityUsage=utility_totals["MPS"],   UtilityUsageUnitString="kg/hr",  
                      UnitPrice=99,   UnitPriceUnitString="$/tonne")
    u_lps   = Utility(TEAInstance=tea, UtilityName="LPS",   UnitBasis="Mass",   UtilityUsage=utility_totals["LPS"],   UtilityUsageUnitString="kg/hr",  
                      UnitPrice=97,   UnitPriceUnitString="$/tonne")


    # 3. Topology Definition & Equipment Exclusion
    if choice_dp1 == 0 and choice_dp2 == 1:
        # Topology [0, 1]: Include all equipment
        excluded_equip = {"P110", "H109"}
    elif choice_dp1 == 0 and choice_dp2 == 0:
        # Topology [0, 0]:
        excluded_equip = {"DC102", "H111", "P105", "H103", "P104", "P110", "H109"}
    else:
        # Topology [1, 0] or [1, 1]: 
        excluded_equip = {"DC102", "H111", "P105", "H103", "P104", "P110", "H109", "H110", "DC101", "H102", "MEG_REAC", "MEG_CAT", "H101", "P103", "P102"}

    # 4. Equipment Sizing and CAPEX Calculation

    # Helper for Heat Exchangers
    def calculate_hex_area(hex_name, q_kw, t_hot_in, t_hot_out, t_cold_in, 
                           t_cold_out, u_coeff=500.0, max_shell_area=1114.8, min_shells=1):
        if q_kw is None or q_kw == 0:
            return {"total_area": 0.0, "num_shells": 1, "area_per_shell": 0.0}
        dt1 = t_hot_in - t_cold_out
        dt2 = t_hot_out - t_cold_in
        if dt1 <= 0 or dt2 <= 0:
            raise ValueError(f"[{hex_name}] Thermal Crossover detected: ΔT1={dt1:.2f}, ΔT2={dt2:.2f}")
        lmtd = dt1 if abs(dt1 - dt2) < 1e-6 else (dt1 - dt2) / math.log(dt1 / dt2)
        total_area = (abs(q_kw) * 1000.0) / (u_coeff * lmtd)
        calculated_shells = math.ceil(total_area / max_shell_area)
        num_shells = max(min_shells, calculated_shells)
        area_per_shell = total_area / num_shells
        return {"total_area": total_area, "num_shells": num_shells, "area_per_shell": area_per_shell} 
    
    MAX_AREA_KETTLE_REBOILER = 1114.8   
    MAX_AREA_SHELL_TUBE      = 1114.8  

    # --- A. EC REACTORS ---
    if "EC_REACT" not in excluded_equip:
        for i in range(1, 12):
            e = Equipment(dbh, tea, EquipmentName=f"EC_REACT_{i}", EquipmentClass="Heat exchanger", EquipmentType="Shell & tube", EquipmentSubtype="Fixed tubesheet", CostDataSource="Seider")
            e.SetSize(1032, "sqm")
            e.SetMaterial("Stainless steel shell/stainless steel tube")
            e.SetOperatingPressure(15, "bar", CalculateDesignPressure=True, DesignPressureUnitString="atm")

    # --- B. MEG REACTORS ---
    if "MEG_REAC" not in excluded_equip:
        for i in range(1, 13):
            e = Equipment(dbh, tea, EquipmentName=f"MEG_REAC_{i}", EquipmentClass="Reactor", EquipmentType="Autoclave", CostDataSource="Turton")
            e.SetSize(13.9, "cum")

    # --- B. DC100 COLUMN ---
    if "DC100" not in excluded_equip:
            p100 = safe_get_node("\\Data\\Blocks\\DC100\\Output\\PRES1")
            dc100_tower = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC100_Tower", EquipmentClass="Pressure vessel", EquipmentType="Tower", CostDataSource="Douglas", Material="Stainless steel", OperatingPressure=p100, OperatingPressureUnitString="bar")
            dc100_tower.SetSize([1.6, 1.21], ["meter", "meter"])
    
            dc100_nr_trays = safe_get_node("\\Data\\Blocks\\DC100\\Input\\NSTAGE")
    
            dc100_trays = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC100_Trays", EquipmentClass="Vessel internals", EquipmentType="Tray", EquipmentSubtype="Sieve", CostDataSource="Douglas", Material="Stainless steel")
            dc100_trays.SetSize([1.6, dc100_nr_trays-2], ["meter", "Unitless"])
    
            dc100_reb_q = abs(safe_get_node("\\Data\\Blocks\\DC100\\Output\\REB_DUTY") *1e9*4.184/3600/1000)
            dc100_reb_calc = calculate_hex_area("DC100_Reboiler", dc100_reb_q, 250, 249, safe_get_node("\\Data\\Blocks\\DC100\\Output\\B_TEMP\\2"), safe_get_node("\\Data\\Blocks\\DC100\\Output\\B_TEMP\\3"), u_coeff=750.0, max_shell_area=MAX_AREA_KETTLE_REBOILER)
            for i in range(1, dc100_reb_calc["num_shells"] + 1):
                Equipment(dbh, tea, EquipmentName=f"DC100_Reboiler_{i}", EquipmentClass="Heat exchanger", EquipmentType="Reboiler", EquipmentSubtype="Kettle", CostDataSource="Seider", SizeValue=dc100_reb_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p100, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")
    
            dc100_cond_q = abs(safe_get_node("\\Data\\Blocks\\DC100\\Output\\COND_DUTY")  *1e9*4.184/3600/1000)
            dc100_cond_calc = calculate_hex_area("DC100_Condenser", dc100_cond_q, safe_get_node("\\Data\\Blocks\\DC100\\Output\\B_TEMP\\2"), safe_get_node("\\Data\\Blocks\\DC100\\Output\\B_TEMP\\1"), 20, 25, u_coeff=850.0, max_shell_area=MAX_AREA_SHELL_TUBE)
            for i in range(1, dc100_cond_calc["num_shells"] + 1):
                Equipment(dbh, tea, EquipmentName=f"DC100_Condenser_{i}", EquipmentClass="Heat exchanger", EquipmentType="Shell & tube", EquipmentSubtype="Fixed tubesheet", CostDataSource="Seider", SizeValue=dc100_cond_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p100, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")
    
            

    # --- C. DC101 COLUMN ---
    if "DC101" not in excluded_equip:
        p101 = safe_get_node("\\Data\\Blocks\\DC101\\Output\\PRES1")
        dc101_tower = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC101_Tower", EquipmentClass="Pressure vessel", EquipmentType="Tower", CostDataSource="Douglas", Material="Stainless steel", OperatingPressure=p101, OperatingPressureUnitString="bar")
        dc101_tower.SetSize([5.25, 25.60], ["meter", "meter"])

        dc101_nr_trays = safe_get_node("\\Data\\Blocks\\DC101\\Input\\NSTAGE")

        dc101_trays = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC101_Trays", EquipmentClass="Vessel internals", EquipmentType="Tray", EquipmentSubtype="Sieve", CostDataSource="Douglas", Material="Stainless steel")
        dc101_trays.SetSize([5.25, dc101_nr_trays-2], ["meter", "Unitless"])

        dc101_reb_q = abs(safe_get_node("\\Data\\Blocks\\DC101\\Output\\REB_DUTY") *1e9*4.184/3600/1000)
        dc101_reb_calc = calculate_hex_area("DC101_Reboiler", dc101_reb_q, 250, 249, safe_get_node("\\Data\\Blocks\\DC101\\Output\\B_TEMP\\29"), safe_get_node("\\Data\\Blocks\\DC101\\Output\\B_TEMP\\30"), u_coeff=750.0, max_shell_area=MAX_AREA_KETTLE_REBOILER) 
        for i in range(1, dc101_reb_calc["num_shells"] + 1):
            Equipment(dbh, tea, EquipmentName=f"DC101_Reboiler_{i}", EquipmentClass="Heat exchanger", EquipmentType="Reboiler", EquipmentSubtype="Kettle", CostDataSource="Seider", SizeValue=dc101_reb_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p101, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")

        dc101_cond_q = abs(safe_get_node("\\Data\\Blocks\\DC101\\Output\\COND_DUTY")  *1e9*4.184/3600/1000)
        dc101_cond_calc = calculate_hex_area("DC101_Condenser", dc101_cond_q, safe_get_node("\\Data\\Blocks\\DC101\\Output\\B_TEMP\\2"), safe_get_node("\\Data\\Blocks\\DC101\\Output\\B_TEMP\\1"), 20, 25, u_coeff=850.0, max_shell_area=MAX_AREA_SHELL_TUBE)
        for i in range(1, dc101_cond_calc["num_shells"] + 1):
            Equipment(dbh, tea, EquipmentName=f"DC101_Condenser_{i}", EquipmentClass="Heat exchanger", EquipmentType="Shell & tube", EquipmentSubtype="Fixed tubesheet", CostDataSource="Seider", SizeValue=dc101_cond_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p101, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")

        

    # --- D. DC102 COLUMN ---
    if "DC102" not in excluded_equip:
        p102 = safe_get_node("\\Data\\Blocks\\DC102\\Output\\PRES1") 
        dc102_tower = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC102_Tower", EquipmentClass="Pressure vessel", EquipmentType="Tower", CostDataSource="Douglas", Material="Stainless steel", OperatingPressure=p102, OperatingPressureUnitString="bar")
        dc102_tower.SetSize([2.5, 42.52], ["meter", "meter"])

        dc102_nr_trays = safe_get_node("\\Data\\Blocks\\DC102\\Input\\NSTAGE")
        dc102_trays = Equipment(DBHandlerInstance=dbh, TEAInstance=tea, EquipmentName="DC102_Trays", EquipmentClass="Vessel internals", EquipmentType="Tray", EquipmentSubtype="Sieve", CostDataSource="Douglas", Material="Stainless steel")
        dc102_trays.SetSize([2.5, dc102_nr_trays-2], ["meter", "Unitless"])

        dc102_reb_q = abs(safe_get_node("\\Data\\Blocks\\DC102\\Output\\REB_DUTY") *1e9*4.184/3600/1000)
        dc102_reb_calc = calculate_hex_area("DC102_Reboiler", dc102_reb_q, 250, 249, safe_get_node("\\Data\\Blocks\\DC102\\Output\\B_TEMP\\44"), safe_get_node("\\Data\\Blocks\\DC102\\Output\\B_TEMP\\45"), u_coeff=750.0, max_shell_area=MAX_AREA_KETTLE_REBOILER)
        for i in range(1, dc102_reb_calc["num_shells"] + 1):
            Equipment(dbh, tea, EquipmentName=f"DC102_Reboiler_{i}", EquipmentClass="Heat exchanger", EquipmentType="Reboiler", EquipmentSubtype="Kettle", CostDataSource="Seider", SizeValue=dc102_reb_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p102, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")

        dc102_cond_q = abs(safe_get_node("\\Data\\Blocks\\DC102\\Output\\COND_DUTY")*1e9*4.184/3600/1000)
        dc102_cond_calc = calculate_hex_area("DC102_Condenser", dc102_cond_q, safe_get_node("\\Data\\Blocks\\DC102\\Output\\B_TEMP\\2"), safe_get_node("\\Data\\Blocks\\DC102\\Output\\B_TEMP\\1"), 20, 25, u_coeff=850.0, max_shell_area=MAX_AREA_SHELL_TUBE)
        for i in range(1, dc102_cond_calc["num_shells"] + 1):
            Equipment(dbh, tea, EquipmentName=f"DC102_Condenser_{i}", EquipmentClass="Heat exchanger", EquipmentType="Shell & tube", EquipmentSubtype="Fixed tubesheet", CostDataSource="Seider", SizeValue=dc102_cond_calc["area_per_shell"], SizeUnitString="sqm", OperatingPressure=p102, OperatingPressureUnitString="bar", Material="Stainless steel shell/stainless steel tube")

    # --- E. FLASH SEPARATORS (Always included) ---
    if "F101" not in excluded_equip:
        f101 = Equipment(dbh, tea, EquipmentName="F101", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=5500, SizeUnitString="lb")
        f101.SetMaterial("Stainless steel 304")
    if "F102" not in excluded_equip:
        f102 = Equipment(dbh, tea, EquipmentName="F102", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=4100, SizeUnitString="lb")
        f102.SetMaterial("Stainless steel 304")
    if "F103" not in excluded_equip:
        f103 = Equipment(dbh, tea, EquipmentName="F103", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=4200, SizeUnitString="lb")
        f103.SetMaterial("Stainless steel 304")
    if "F104" not in excluded_equip:
        f104 = Equipment(dbh, tea, EquipmentName="F104", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=2600, SizeUnitString="lb")
        f104.SetMaterial("Stainless steel 304")
    if "F105" not in excluded_equip:
        f105 = Equipment(dbh, tea, EquipmentName="F105", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=2700, SizeUnitString="lb")
        f105.SetMaterial("Stainless steel 304")
    if "F106" not in excluded_equip:
                f106 = Equipment(dbh, tea, EquipmentName="F106", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=4200, SizeUnitString="lb")
                f106.SetMaterial("Stainless steel 304")
    if "F107" not in excluded_equip:
            f107 = Equipment(dbh, tea, EquipmentName="F107", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=2600, SizeUnitString="lb")
            f107.SetMaterial("Stainless steel 304")
    if "F108" not in excluded_equip:
                f108 = Equipment(dbh, tea, EquipmentName="F108", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=2700, SizeUnitString="lb")
                f108.SetMaterial("Stainless steel 304")    
    if "F109" not in excluded_equip:
                    f109 = Equipment(dbh, tea, EquipmentName="F109", EquipmentClass="Pressure vessel", EquipmentType="Vertical", CostDataSource="TowlerSinnott", SizeValue=4200, SizeUnitString="lb")
                    f109.SetMaterial("Stainless steel 304")

    # --- F. PUMPS ---
    pump_specs = [
        ("P101", "Stainless steel (low grades)"),
        ("P102", "Stainless steel (low grades)"),
        ("P103", "Stainless steel (low grades)"),
        ("P104", "Stainless steel (low grades)"),
        ("P105", "Stainless steel (low grades)"),
        ("P106", "Stainless steel (low grades)"),
        ("P107", "Stainless steel (low grades)"),
        ("P108", "Stainless steel (low grades)"),
        ("P109", "Stainless steel (low grades)"),
        ("P110", "Stainless steel (low grades)"),
        ("P111", "Stainless steel (low grades)"),
        ("P112", "Stainless steel (low grades)"),
        ("P113", "Stainless steel (low grades)")
    ]

    for name, mat in pump_specs:
        if name not in excluded_equip:
            kw_val = safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\BRAKE_POWER")
            pressure = safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\POC")
            temp = safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\TOC")
            # Set a minimum threshold of 4.0 kW (the lower limit for pump cost correlations)
            # This stops the extrapolation warning.
            cost_size_kw = max(float(kw_val), 4.0)
            p = Equipment(dbh, tea, EquipmentName=name, EquipmentClass="Pump", EquipmentType="Centrifugal",
                          EquipmentSubtype="General", CostDataSource="Smith", SizeValue=cost_size_kw, SizeUnitString="kW",
                          OperatingPressure=pressure, OperatingPressureUnitString="bar",
                          OperatingTemperature=temp, OperatingTemperatureUnitString="C")
            p.SetMaterial(mat)

    # --- G. HEAT EXCHANGERS ---
    MIN_SHELL_TUBE_AREA_SQM = 14.0  # Approx 150 sqft boundary

    UTILITY_TEMPS = {
        "COOLW": (20.0, 25.0),
        "HPS":   (250.0, 249.0),
        "LPS":   (125.0, 124.0), 
        "MPS":   (175.0, 174.0),
    }

    he_specs = [
        ("H101", 750, MAX_AREA_SHELL_TUBE, "MPS",   "HOT"),
        ("H102", 750, MAX_AREA_SHELL_TUBE, "MPS",   "HOT"),
        ("H103", 750, MAX_AREA_SHELL_TUBE, "HPS",   "HOT"),
        ("H104", 750, MAX_AREA_SHELL_TUBE, "LPS",   "HOT"),
        ("H105", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H106", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H107", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H108", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H109", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H110", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H111", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H112", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H113", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H114", 500, MAX_AREA_SHELL_TUBE, "COOLW", "COLD"),
        ("H115", 750, MAX_AREA_SHELL_TUBE, "MPS", "HOT"),
        
    ]

    for name, u_val, max_shell_area, util_type, util_role in he_specs:
        if name not in excluded_equip:
            p_bar = safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\B_PRES")
            q_duty = abs(safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\QCALC"))*1e9*4.184/3600/1000
            t_proc_out = safe_get_node(f"\\Data\\Blocks\\{name}\\Output\\B_TEMP")
            t_proc_in = safe_get_node(f"\\Data\\Streams\\{name}IN\\Output\\RES_TEMP")

            t_util_in, t_util_out = UTILITY_TEMPS[util_type]
            if util_role == "COLD":
                t_h_in, t_h_out = t_proc_in, t_proc_out
                t_c_in, t_c_out = t_util_in, t_util_out
            else:
                t_h_in, t_h_out = t_util_in, t_util_out
                t_c_in, t_c_out = t_proc_in, t_proc_out

            hex_calc = calculate_hex_area(name, q_duty, t_h_in, t_h_out, t_c_in, t_c_out, u_coeff=u_val, max_shell_area=max_shell_area)
            
            # Explicitly take the divided area per parallel shell/exchanger
            area_per_shell = hex_calc["area_per_shell"]

            # Determine equipment specs based on the divided per-shell area
            if area_per_shell < MIN_SHELL_TUBE_AREA_SQM:
                eq_type = "Double-pipe"
                cost_source = "TowlerSinnott"
                subtype = None
                material = "Stainless steel 316"
            else:
                eq_type = "Shell & tube"
                cost_source = "Seider"
                subtype = "Fixed tubesheet"
                material = "Stainless steel shell/stainless steel tube"

            for s in range(1, hex_calc["num_shells"] + 1):
                shell_name = f"{name}_{s}" if hex_calc["num_shells"] > 1 else name
                
                # Base parameters for all heat exchangers
                equip_kwargs = {
                    "DBHandlerInstance": dbh,
                    "TEAInstance": tea, 
                    "EquipmentName": shell_name, 
                    "EquipmentClass": "Heat exchanger", 
                    "EquipmentType": eq_type,
                    "CostDataSource": cost_source, 
                    "SizeValue": area_per_shell,  # Correctly using divided area per unit
                    "SizeUnitString": "sqm"
                }
                
                # Pass subtype ONLY if it exists (i.e. Shell & tube)
                if subtype:
                    equip_kwargs["EquipmentSubtype"] = subtype

                # Pass pressure ONLY if it is NOT Double-pipe
                if eq_type != "Double-pipe":
                    equip_kwargs["OperatingPressure"] = p_bar
                    equip_kwargs["OperatingPressureUnitString"] = "bar"

                e = Equipment(**equip_kwargs)
                e.SetMaterial(material)

    # --- H. Compressors ---
    compressor_names = ["C101", "C102", "C103", "C104", "C105", "C106", "C107", "C108", "C109"]
    for c_name in compressor_names:
        if c_name not in excluded_equip:
            c_power = float(safe_get_node(f"\\Data\\Blocks\\{c_name}\\Output\\BRAKE_POWER"))
            
            # Switch to Rotary (Turton) if power is under 75 kW to stay within correlation limits
            if c_power < 75.0:
                comp = Equipment(
                    DBHandlerInstance=dbh, 
                    TEAInstance=tea, 
                    EquipmentName=c_name, 
                    EquipmentClass="Compressor", 
                    EquipmentType="Rotary", 
                    CostDataSource="Turton", 
                    SizeValue=c_power,
                    SizeUnitString="kW"
                )
            else:
                comp = Equipment(
                    DBHandlerInstance=dbh, 
                    TEAInstance=tea, 
                    EquipmentName=c_name, 
                    EquipmentClass="Compressor", 
                    EquipmentType="Centrifugal", 
                    CostDataSource="TowlerSinnott", 
                    SizeValue=c_power,
                    SizeUnitString="kW"
                )
                comp.SetMaterial("Stainless steel 316")         

    # --- I. Catalysts ---
    EC_CAT = Catalyst(TEAInstance = tea,
                CatalystName = "EC_CAT",
                UnitBasis = "Mass",
                CatalystAmount = 483,
                CatalystAmountUnitString = "kg",
                UnitPrice = 1500,
                UnitPriceUnitString = "$/kg",
                CatalystLifetime = 5,
                CatalystLifetimeUnitString = "year"
                )
    if "MEG_CAT" not in excluded_equip:
        MEG_CAT = Catalyst(TEAInstance = tea,
                    CatalystName = "MEG_CAT",
                    UnitBasis = "Mass",
                    CatalystAmount = 228000,
                    CatalystAmountUnitString = "kg",
                    UnitPrice = 30.7,
                    UnitPriceUnitString = "$/kg",
                    CatalystLifetime = 3,
                    CatalystLifetimeUnitString = "year"
                    )
    # 5. Financial Metrics
    USD_TO_EUR = 0.9
    opex_list = tea.GetOPEX()
    # Average annual OPEX across all operational years
    avg_annual_opex = sum(opex_list) / len(opex_list) * USD_TO_EUR

    annualizedCapEx = tea.GetAnnualisedCAPEX() * USD_TO_EUR
    anualOpEx       = avg_annual_opex 
    income          = tea.GetProductStreamsTotalRevenue() * USD_TO_EUR
    raw_mat_cost    = tea.GetFeedStreamsTotalCostRate() * USD_TO_EUR

    profit          = income - anualOpEx - annualizedCapEx
    objective_value_profit = -1.0 * profit

    # =========================================================================
    # DETAILED TEA & UTILITIES BREAKDOWN PRINTS
    # =========================================================================
    # 1. Total CAPEX
    #total_capex = tea.GetCAPEX()

    # 2. Utility Usages & Steam Power Calculations
    #elec_usage_kw    = utility_totals.get("ELEC", 0.0)   # kW
    #coolw_usage_kgh  = utility_totals.get("COOLW", 0.0)  # kg/h

    # Helper to calculate thermal power (MW) from Aspen's UTL_DUTY (Gcal/h)
    #def get_steam_duty_mw(util_name):
    #    total_gcal_h = 0.0
    #    for block in blocks_by_utility.get(util_name, []):
    #        duty_val = safe_get_node(f"\\Data\\Utilities\\{util_name}\\Output\\UTL_DUTY\\{block}")
    #        if duty_val:
    #            total_gcal_h += abs(duty_val)
    #    return total_gcal_h * (4184.0 / 3600.0)  # Gcal/h -> MW

    #hps_usage_mw   = get_steam_duty_mw("HPS")
    #mps_usage_mw   = get_steam_duty_mw("MPS")
    #lps_usage_mw   = get_steam_duty_mw("LPS")
    #total_steam_mw = hps_usage_mw + mps_usage_mw + lps_usage_mw

    # 3. OPEX Component Breakdown (Variable vs Fixed)
    #raw_materials_cost_yr = tea.GetFeedStreamsTotalCostRate()
    #utilities_cost_yr     = tea.GetUtilitiesTotalCostRate()
    #var_opex_yr = raw_materials_cost_yr + utilities_cost_yr

    #fixed_opex_yr = avg_annual_opex - var_opex_yr

    # 4. Print Detailed Metrics to Console
    #print("\n" + "=" * 60)
    #print("      DETAILED CAPEX, OPEX & UTILITY BREAKDOWN")
    #print("=" * 60)
    #print("  CAPITAL EXPENDITURE:")
    #print(f"    - Total CAPEX               : ${total_capex:14,.2f}")
    #print(f"    - Annualized CAPEX          : ${annualizedCapEx:14,.2f} /yr")
    #print("-" * 60)
    #print("  OPERATING COSTS (OPEX):")
    #print(f"    - Variable OPEX             : ${var_opex_yr:14,.2f} /yr")
    #print(f"      * Raw Materials           : ${raw_materials_cost_yr:14,.2f} /yr")
    #print(f"      * Utilities Cost          : ${utilities_cost_yr:14,.2f} /yr")
    #print(f"    - Fixed OPEX                : ${fixed_opex_yr:14,.2f} /yr")
    #print(f"    - Total OPEX                : ${anualOpEx:14,.2f} /yr")
    #print("-" * 60)
    #print("  UTILITY CONSUMPTION RATES:")
    #print(f"    - Electricity Usage         : {elec_usage_kw:14,.2f} kW")
    #print(f"    - Cooling Water Usage       : {coolw_usage_kgh:14,.2f} kg/h ({coolw_usage_kgh/1000:,.2f} t/h)")
    #print(f"    - Total Steam Usage         : {total_steam_mw:14,.2f} MW")
    #print(f"      * High-Pressure Steam    : {hps_usage_mw:14,.2f} MW")
    #print(f"      * Medium-Pressure Steam  : {mps_usage_mw:14,.2f} MW")
    #print(f"      * Low-Pressure Steam     : {lps_usage_mw:14,.2f} MW")
    #print("=" * 60 + "\n")

    
    # 6. Extraction of Product Purities & Constraint Evaluation
    target_dmc_purity = 0.999
    target_meg_purity = 0.999
    target_ec_purity  = 0.9995  

    dmc_purity = safe_get_node("\\Data\\Streams\\DMC\\Output\\MASSFRAC\\MIXED\\DMC")
    meg_purity = safe_get_node("\\Data\\Streams\\MEG\\Output\\MASSFRAC\\MIXED\\MEG")
    ec_purity  = safe_get_node("\\Data\\Streams\\EC\\Output\\MASSFRAC\\MIXED\\EC")

    # Default all constraint penalties to 0.0 (satisfied/inactive)
    g_dmc = 0.0
    g_meg = 0.0
    g_ec  = 0.0

    # Route-specific constraints
    # MIDACO treats inequality constraints as feasible when g(x) >= 0,
    # so purity >= target is written as g = purity - target.
    # Note: the article runs used g = target - purity (reversed sign). This had no
    # effect on the results because product purities are fixed by design specs in
    # the Aspen Plus flowsheets, so g = 0 at every converged point (see README).
    if choice_dp1 == 0 and choice_dp2 == 1:
        g_dmc = dmc_purity - target_dmc_purity
        g_meg = meg_purity - target_meg_purity

    elif choice_dp1 == 0 and choice_dp2 == 0:
        g_meg = meg_purity - target_meg_purity

    else:
        g_ec = ec_purity - target_ec_purity

    ineq_constraints = [float(g_dmc), float(g_meg), float(g_ec)]

  # =========================================================================
    # DYNAMIC LCA SINGLE SCORE OBJECTIVE (Objective 2) VIA OPENLCA IPC
    # =========================================================================
    # 1. Compute dynamic material ratios (kg/kg) and utility duties (MJ/kg) per LCA process
    proc_exchanges = calculate_process_utilities(
        block_per_process_lca, 
        blocks_by_utility, 
        safe_get_node)

    # 2. Map calculated values to openLCA Global Parameter names
    # 3. Extract mass flow rates (kg/h) from Aspen streams
    eo_flow  = safe_get_node("\\Data\\Streams\\EO\\Output\\MASSFLMX\\MIXED")
    ec_flow  = safe_get_node("\\Data\\Streams\\WDC100\\Output\\MASSFLMX\\MIXED")
    dmc_flow = safe_get_node("\\Data\\Streams\\DMC\\Output\\MASSFLMX\\MIXED")
    meg_flow = safe_get_node("\\Data\\Streams\\MEG\\Output\\MASSFLMX\\MIXED")
    dmc_flow_for00 = safe_get_node("\\Data\\Streams\\DMCMET-S\\Output\\MASSFLOW\\MIXED\\DMC")
    co2_flow = safe_get_node("\\Data\\Streams\\CO2\\Output\\MASSFLMX\\MIXED")
    metoh_flow = safe_get_node("\\Data\\Streams\\METOH\\Output\\MASSFLMX\\MIXED")
    ecdmc_flow = safe_get_node("\\Data\\Streams\\ECDMC\\Output\\MASSFLMX\\MIXED")

    lca_parameters = {
        "p_elec_ec": proc_exchanges["Ethylene Carbonate Production (Custom)"]["electricity"],
        "p_steam_ec": proc_exchanges["Ethylene Carbonate Production (Custom)"]["steam"],
        "p_co2_ec": co2_flow / ec_flow if ec_flow > 1e-6 else 0.0,
        "p_eo_ec": eo_flow / ec_flow if ec_flow > 1e-6 else 0.0,
        
        "p_elec_trans_full": proc_exchanges["Transesterification of EC and Green Methanol - Full"]["electricity"],
        "p_steam_trans_full": proc_exchanges["Transesterification of EC and Green Methanol - Full"]["steam"],
        "p_metoh_trans_full": metoh_flow / dmc_flow if dmc_flow > 1e-6 else 0.0,
        "p_ec_trans_full": ecdmc_flow / dmc_flow if dmc_flow > 1e-6 else 0.0,
        
        "p_elec_trans_meg": proc_exchanges["Transesterification of EC and Green Methanol - Only MEG"]["electricity"],
        "p_steam_trans_meg": proc_exchanges["Transesterification of EC and Green Methanol - Only MEG"]["steam"],
        "p_ec_trans_meg": ecdmc_flow / dmc_flow_for00 if dmc_flow_for00 > 1e-6 else 0.0,
        "p_metoh_trans_meg": metoh_flow / dmc_flow_for00 if dmc_flow_for00 > 1e-6 else 0.0,
    }

    # 4. Connect client and calculate Single Score
    try:
        client = ipc.Client(8080)

        # 5. Calculate CCU impact (Pt/h) and Fossil benchmark impact (Pt/h) by topology
        if int(round(choice_dp1)) == 1:
            # Routes [1, 0] or [1, 1] -> Produces EC
            ccu_score_per_kg = calculate_product_system_single_score(
                product_system_name="[1,1] or [1,0]",
                parameters_dict=lca_parameters,
                client=client
            )
            fossil_ec_per_kg = calculate_product_system_single_score(
                product_system_name="EC Fossil",
                parameters_dict={},
                client=client
            )

            ccu_total_pt_h    = ccu_score_per_kg * ec_flow
            fossil_total_pt_h = fossil_ec_per_kg * ec_flow

        else:
            # Routes [0, 1] or [0, 0] -> Produces both DMC and MEG
            if int(round(choice_dp2)) == 1:
                target_product_system = "[0,1]"
                dmc_prod_flow = dmc_flow
            else:
                target_product_system = "[0,0]"
                dmc_prod_flow = dmc_flow_for00

            ccu_score_per_kg = calculate_product_system_single_score(
                product_system_name=target_product_system,
                parameters_dict=lca_parameters,
                client=client
            )
            fossil_dmc_per_kg = calculate_product_system_single_score(
                product_system_name="DMC Fossil",
                parameters_dict={},
                client=client
            )
            fossil_meg_per_kg = calculate_product_system_single_score(
                product_system_name="MEG Fossil",
                parameters_dict={},
                client=client
            )

            ccu_total_pt_h    = ccu_score_per_kg * dmc_prod_flow
            fossil_total_pt_h = (fossil_dmc_per_kg * dmc_prod_flow) + (fossil_meg_per_kg * meg_flow)

        # 6. Net difference (CCU - Fossil) scaled per kg of EO processed
        if eo_flow > 1e-6:
            lca_obj = (ccu_total_pt_h - fossil_total_pt_h) / eo_flow
        else:
            lca_obj = 9999.0  # Penalty if EO feed stream flow is zero
    except Exception as e:
                print(f"Warning: Failed openLCA calculation: {e}")
                lca_obj = 9999.0  # High penalty score on failure

    # =========================================================================
    # EVALUATION SUMMARY PRINT
    # =========================================================================
    print("\n" + "=" * 55)
    print(f"       EVALUATION SUMMARY | TOPOLOGY [{choice_dp1}, {choice_dp2}]")
    print("=" * 55)
    print("  PRODUCT PURITIES:")
    print(f"    - DMC Purity : {dmc_purity * 100:6.3f}%  (Target: {target_dmc_purity * 100:.2f}%)")
    print(f"    - MEG Purity : {meg_purity * 100:6.3f}%  (Target: {target_meg_purity * 100:.2f}%)")
    print(f"    - EC Purity  : {ec_purity * 100:6.3f}%  (Target: {target_ec_purity * 100:.3f}%)")
    print("-" * 55)
    print("  FINANCIAL BREAKDOWN (€/yr):")
    print(f"    + Sales Income      : €{income:14,.2f}")
    print(f"    - Raw Material Costs: €{raw_mat_cost:14,.2f}")
    print(f"    - Total OPEX        : €{anualOpEx:14,.2f}")
    print(f"    - Total CAPEX       : €{tea.GetCAPEX():14,.2f}")
    print(f"    - Annualized CAPEX  : €{annualizedCapEx:14,.2f}")
    print("-" * 55)
    print(f"  NET PROFIT            : €{profit:14,.2f} /yr")

    # Calculate micro-points for clean console logging
    lca_obj_upt = lca_obj * 1e6

    print(f"  Single Score (Pt/kg EO)     : {lca_obj:14.6e} Pt")
    print(f"  Single Score (uPt/kg EO)    : {lca_obj_upt:14.4f} uPt")
    print("=" * 55 + "\n")
    
    # Return both objectives: [Obj1 (-Profit), Obj2 (LCA)] and constraints
    return [objective_value_profit, lca_obj], ineq_constraints


# =============================================================================
# 6. SUPERSTRUCTURE CONVERGENCE CHECK
# =============================================================================

def is_simulation_status_acceptable(cv_status):
    """
    STRICT STATUS CHECK: Only accept completely converged runs (CVSTAT == 0).
    Any block errors or unconverged profiles return False, forcing a MIDACO penalty.
    """
    if cv_status == 0:
        return True
    else:
        print(f"Simulation failed convergence.")
        return False


# =============================================================================
# 7. DIRECT EXECUTION
# =============================================================================
if __name__ == "__main__":
    print("\n" + "="*60)
    print("   Launching MIDACO Optimization From Main Script")
    print("="*60)
    import midaco_solver_article