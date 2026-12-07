import os
import midaco
from aspen_interface_article import Aspen
import problem_setup_article as cfg

RES_OK = 0
RES_NOT_CONV = -1

aspen_needs_restart = False

def problem_function(x):
    global aspen_needs_restart, aspen
    # Automatic MID-LOOP RECOVERY
    # If the RPC server died on a previous step, we revive it right here before continuing
    if aspen_needs_restart:
        print("\n[RECOVERY RUNNING] RPC server dropped out. Rebuilding clean Aspen instance mid-optimization...")
        try:
            aspen.CloseSimulation()
        except:
            pass
        try:
            aspen = Aspen(workingPath, cfg.WORKING_FILE)
            aspen_needs_restart = False
            print("[RECOVERY SUCCESS] Fresh Aspen session is online. Continuing optimization...")
        except Exception as recovery_error:
            print(f"[RECOVERY FAILED] Critical error re-launching Aspen: {recovery_error}")
            # If restart fails, penalize this step and try again next iteration
            f = [1.e300] * len(aspen.obj_func)
            g = [0.0] * (len(aspen.eq_cons) + len(aspen.ineq_cons))
            if len(g) == 0: g = [0.0]
            return f, g

    i = 0
    for name in aspen.cont_act:
        aspen.cont_act[name] = x[i]
        i += 1
    for name in aspen.ord_act:
        aspen.ord_act[name] = x[i]
        i += 1
    for name in aspen.cat_act:
        aspen.cat_act[name] = x[i]
        i += 1
        
    try:
        result = aspen.RunSimulation(False) 
            
    except Exception as e:
        print(f"\nWarning: Aspen COM link broke: {e}")
        # Mark that the connection is totally dead (RPC server lost)
        aspen_needs_restart = True
        result = RES_NOT_CONV
        
    if result == RES_OK:
        f = list(aspen.obj_func.values())
        g = list(aspen.eq_cons.values()) + list(aspen.ineq_cons.values())
    else:
        f = [1.e300] * len(aspen.obj_func)
        g = [0.0] * (len(aspen.eq_cons) + len(aspen.ineq_cons))
        
    if len(g) == 0:
        g = [0.0]
    return f, g    

current_dir = os.path.dirname(os.path.abspath(__file__))
workingPath = os.path.join(current_dir, cfg.SIM_FOLDER_NAME)
 
aspen = Aspen(workingPath, cfg.WORKING_FILE)

# MIDACO license key: MIDACO is commercial software and its key is personal.
# Provide your own key either in the environment variable MIDACO_KEY or in a
# file named "midaco_key.txt" next to this script (excluded from git).
_key_file = os.path.join(current_dir, "midaco_key.txt")
if os.environ.get("MIDACO_KEY"):
    key = os.environ["MIDACO_KEY"].encode()
elif os.path.isfile(_key_file):
    with open(_key_file, encoding="utf-8") as fh:
        key = fh.read().strip().encode()
else:
    raise RuntimeError("No MIDACO license key found. Set MIDACO_KEY or create midaco_key.txt (see README).")
problem = {} 
option  = {} 

problem['@'] = problem_function

# Dynamic Problem Dimensions obtained from problem_setup_article.py
problem['o']  = cfg.N_OBJ   # Objectives
problem['n']  = cfg.N_CONT + cfg.N_ORD + (cfg.N_CAT if cfg.N_CAT else 0)  # Total Variables
problem['ni'] = cfg.N_ORD   # Integer variables
problem['m']  = cfg.N_EQ + cfg.N_INEQ  # Total constraints
problem['me'] = cfg.N_EQ    # Equality constraints 

# Bounds from problem_setup_article.py 
problem['xl'] = cfg.LOWER_BOUNDS
problem['xu'] = cfg.UPPER_BOUNDS

#Defining initial guess for the optimization problem
# Calculate the middle values for the continuous section
cont_start = [(l + u) / 2 
    for l, u in zip(cfg.LOWER_BOUNDS[:cfg.N_CONT], cfg.UPPER_BOUNDS[:cfg.N_CONT])]

# Take the  upper bound values for the discrete section
ord_start = cfg.UPPER_BOUNDS[cfg.N_CONT : cfg.N_CONT + cfg.N_ORD]

# Combine them together into the starting guess
problem['x'] = cont_start + ord_start


# MIDACO Runtime Variables from problem_setup_article.py
option['maxeval']   = cfg.MAX_EVAL 
option['maxtime']   = cfg.MAX_TIME 
option['printeval'] = cfg.PRINT_EVAL  
option['save2file'] = cfg.SAVE_TO_FILE  

# Advanced Solver Settings from problem_setup_article.py
option['param1']  = cfg.ACCURACY   # Constraint precision
option['param2']  = cfg.SEED       # SEED
option['param3']  = cfg.FSTOP      # Value targeting 
option['param4']  = 0.0            # ALGOSTOP 
option['param5']  = cfg.EVALSTOP   # EVALSTOP (Default safe limit)
option['param6']  = cfg.FOCUS      # Exploration vs Exploitation focus
option['param7']  = cfg.ANTS       # Ant population size
option['param8']  = cfg.KERNEL            # KERNEL 
option['param9']  = 0.0            # ORACLE 
option['param10'] = 0.0            # PARETOMAX
option['param11'] = 0.0            # EPSILON 
option['param12'] = cfg.BALANCE    # BALANCE
option['param13'] = 0.0            # CHARACTER

option['parallel'] = 0 # 0 or 1 = Serial Mode (Single CPU core). 

# EXECUTE ENGINE
print("Config Parameters Validated. Launching MIDACO loop...")
solution = midaco.run(problem, option, key)

print("\n--- OPTIMIZATION RESULTS ---")
print(f"Best Objective F(X): {solution['f']}")
print(f"Constraint Violations G(X): {solution['g']}")
print(f"Optimal Decision Input Vector X: {solution['x']}")

# POST-OPTIMIZATION CLEANUP AND VERIFICATION
# Reconnect to Aspen if it happened to be dead at the final step
if aspen_needs_restart:
    print("\nAspen engine was dead. Re-launching a clean instance to save final results...")
    try:
        aspen.CloseSimulation()  # FIX: Correct method call
    except:
        pass
    aspen = Aspen(workingPath, cfg.WORKING_FILE)
    aspen_needs_restart = False

# Final cleanup run using optimal points
x = solution['x']
i = 0
for name in aspen.cont_act:
    aspen.cont_act[name] = x[i]
    i += 1
for name in aspen.ord_act:
    aspen.ord_act[name] = x[i]
    i += 1
for name in aspen.cat_act:
    aspen.cat_act[name] = x[i]
    i += 1

print("\nRunning final simulation with optimal parameters...")
aspen.RunSimulation(True) 
aspen.SaveAsSimulation("optimal.apw", True)  
print("Final optimized simulation saved successfully!")  
aspen.CloseSimulation()
print("Process completed safely.")