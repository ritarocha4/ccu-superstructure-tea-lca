import os
import numpy as np
from Code_Library_Aspen import Simulation 
import problem_setup_article as cfg  #Import Configuration Hub

class Aspen:
    def __init__(self, workingPath, workingFile):
        self.cont_act = {}
        self.ord_act = {}
        self.cat_act = {}
        self.obj_func = {}
        self.eq_cons = {}
        self.ineq_cons = {}
        
        self.workingPath = workingPath
        self.workingFile = workingFile
        self.sim = Simulation(workingFile, workingPath, VISIBILITY=False)

        self.ihRoot = self.sim.AspenSimulation.Tree
        self.strBlocks = '\\Data\\Blocks\\'
        self.strStreams = '\\Data\\Streams\\'
        
        self.run_counter = 0             # Track number of runs
        self.last_discrete_state = None  # Track the previous discrete decision [DP1, DP2]
        self.force_reinit_interval = 1   # Force a reinit every x runs to clear potential bad math profiles
        self.previous_run_failed = False # Track if the previous run failed to converge

        # Build dictionaries dynamically from config setup
        if cfg.N_CONT:
            for x in range(cfg.N_CONT):
                self.cont_act.update({"param"+str(x+1): ""})
        if cfg.N_ORD:
            for x in range(cfg.N_ORD):
                self.ord_act.update({"param"+str(x+1): ""})
        if cfg.N_CAT:
            for x in range(cfg.N_CAT):
                self.cat_act.update({"param"+str(x+1): ""})
        if cfg.N_OBJ:
            for x in range(cfg.N_OBJ):
                self.obj_func.update({"param"+str(x+1): ""})
        if cfg.N_EQ:
            for x in range(cfg.N_EQ):
                self.eq_cons.update({"param"+str(x+1): ""})
        if cfg.N_INEQ:   
            for x in range(cfg.N_INEQ):
                self.ineq_cons.update({"param"+str(x+1): ""})

    def Rec_Variables(self, print_data):
        x = np.zeros(len(list(self.cont_act.values())))
        y = np.zeros(len(list(self.ord_act.values())))
        c = np.zeros(len(list(self.cat_act.values())))

        for w in range(len(x)): 
            x[w] = self.cont_act["param" + str(w+1)]
        for i in range(len(y)):
            y[i] = self.ord_act["param" + str(i+1)]
        for k in range(len(c)):
            c[k] = self.cat_act["param" + str(k+1)]
            
        if print_data:
            print(list(x), list(y), list(c))
        return list(x), list(y), list(c)

    def RunSimulation(self, TrueorFalse):
        # Increment the run counter
        self.run_counter += 1

        # Unpack values from MIDACO array
        x_Midaco, y_Midaco, c_midaco = self.Rec_Variables(False)

        # Identify current discrete state (DP1 and DP2)
        current_discrete_state = (int(round(y_Midaco[0])), int(round(y_Midaco[1]))) if len(y_Midaco) >= 2 else (0, 1)
        
        need_reinit = False
        # Pass variables to the config mapping function
        cfg.map_inputs_to_aspen(self.sim, self.ihRoot, self.strBlocks, x_Midaco, y_Midaco)

        # Check all conditions for reinitialization
        # Condition A: Previous run failed to converge
        if self.previous_run_failed:
            print("Previous run failed/unconverged. Forcing reinit...")
            need_reinit = True
        # Condition B: Discrete state has changed since last run
        elif current_discrete_state != self.last_discrete_state:
                need_reinit = True
        # Condition C: Safety flush interval reached (every force_reinit_interval runs)
        elif self.run_counter % self.force_reinit_interval == 0:
            print(f"Safety counter reached {self.run_counter} runs. Performing routine flush...")
            need_reinit = True

        if need_reinit:
            try:
                self.sim.EngineReinit() 
            except Exception as reinit_error:
                print(f"Reinit warning: {reinit_error}")
            
        
        # Update trackers for the next run
        self.last_discrete_state = current_discrete_state

        # 3. Run the simulation Engine
        self.sim.EngineRun()
        
        # 4. Check Convergence Status
        cv_status_node = self.ihRoot.FindNode("\\Data\\Results Summary\\Run-Status\\Output\\CVSTAT")
        cv_status = cv_status_node.Value if cv_status_node else 0
        
        # 5. Ask problem_setup_article whether this CVSTAT code is acceptable
        if cfg.is_simulation_status_acceptable(cv_status):
            print(f"Simulation loop converged! (Convergence code: {cv_status})")
            result = 0
            self.previous_run_failed = False  # Reset the failure tracker
            
            obj_vals, ineq_vals = cfg.get_outputs_from_aspen(self.sim, self.ihRoot, self.strBlocks, x_Midaco, y_Midaco)
            
            if isinstance(obj_vals, (list, tuple)):
                for idx, val in enumerate(obj_vals):
                    self.obj_func[f"param{idx+1}"] = float(val)
            else:
                self.obj_func["param1"] = float(obj_vals)
            if cfg.N_INEQ > 0:
                if isinstance(ineq_vals, (list, tuple)):
                    for idx, val in enumerate(ineq_vals):
                        self.ineq_cons[f"param{idx+1}"] = float(val)
                else:
                    self.ineq_cons["param1"] = float(ineq_vals)
                
        else:
            result = -1
            self.previous_run_failed = True  # Mark the failure tracker
            print(f"Simulation convergence failed. CVSTAT reported a hard error ({cv_status}).")
            print("Next run will be forced to Reinit to clear bad math profiles.")
            
        return result
    
    def ResetSimulation(self):
        self.sim.EngineReinit()
    def SaveAsSimulation(self, Filename, overwrite):
        self.sim.SaveAs(Filename, overwrite)
    def SaveSimulation(self):
        self.sim.Save()
    def CloseSimulation(self):
        self.sim.CloseAspen()