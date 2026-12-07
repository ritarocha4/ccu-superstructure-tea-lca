# Tailoring Carbon Utilization towards Sustainable and Profitable Products

**Superstructure Optimization for Product Selection and Process Design**

Code used for the multi-objective (economic + environmental) superstructure optimization of the
co-production of ethylene carbonate (EC), dimethyl carbonate (DMC) and monoethylene glycol (MEG) from
captured CO₂, bio-derived ethylene oxide (EO) and green methanol, presented in:

> R. R. Rocha, M. Viegas, A. Piña-Martínez, C. Bacariza, H. A. Matos, P. S. F. Mendes.
> *Tailoring Carbon Utilization towards Sustainable and Profitable Products: Superstructure Optimization
> for Product Selection and Process Design.* Manuscript in preparation, 2026.

The framework couples four tools in a closed loop. At every optimization iteration the process is simulated,
costed and assessed:

- **Aspen Plus™**: rigorous process simulation of the superstructure, via the COM interface
- **MIDACO**: mixed-integer ant-colony solver for the multi-objective MINLP
- **ccu_tailor**: open-source techno-economic assessment (TEA) engine (equipment costing, utilities, profit)
- **openLCA**: life cycle assessment (EF v3.1 single score), updated through the openLCA IPC server

```
MIDACO proposes a design (x continuous, y binary)
        │
        ▼
Aspen Plus simulates it ──── not converged ──► penalize objectives, next candidate
        │ converged
        ▼
TEA (ccu_tailor) → f1 = −Net Annual Profit
LCA (openLCA)    → f2 = ΔEF single score vs. fossil benchmark (µPt/kg EO)
        │
        ▼
stop criterion met? ── no ──► next candidate
        │ yes
        ▼
Pareto-optimal designs
```

## Optimization problem

**Objectives** (both minimized):
1. Negative Net Annual Profit (NAP)
2. Net Environmental Footprint, f_env (EF v3.1 single score, µPt/kg EO): the CCU process minus the fossil
   routes producing the same product slate (system expansion), per kg of EO fed

**Constraints:** product purities DMC ≥ 99.9 wt%, MEG ≥ 99.9 wt%, EC ≥ 99.95 wt%.

**Decision variables** (in the order used by `LOWER_BOUNDS` / `UPPER_BOUNDS` in `problem_setup_article.py`):

| # | Variable | Aspen block | Bounds |
|---|---|---|---|
| x1 | DC101 feed temperature (°C) | H102 | 110 – 165 |
| x2 | DC102 feed temperature (°C) | H103 | 120 – 190 |
| x3 | Transesterification reactor feed temperature (°C) | H101 | 140 – 160 |
| x4 | DC100 feed temperature (°C) | H115 | 95 – 165 |
| x5 | CO₂/EO recycle purge fraction (–) | purge splitter | 0.05 – 0.10 |
| x6 | Methanol recycle purge fraction (–) | purge splitter | 0.05 – 0.10 |
| y1 | DP1 (binary) | structural switch | 0 / 1 |
| y2 | DP2 (binary) | structural switch | 0 / 1 |

### Superstructure routes

| DP1, DP2 | Route | Products | Aspen file |
|---|---|---|---|
| `[1,x]` | Route 1: direct EC synthesis, no transesterification | EC (99.95 wt%) | `new_[1,0].bkp` |
| `[0,0]` | Route 2: partial separation; the DMC/MeOH azeotropic mixture is sold off-site | MEG (99.9 wt%) + DMC/MeOH mixture | `new_[0,0].bkp` |
| `[0,1]` | Route 3: full transesterification with DMC purification (DC102) and methanol recycle | DMC (99.9 wt%) + MEG (99.9 wt%) | `new_[0,1].bkp` |

The flowsheet is reconfigured during the optimization: depending on DP1/DP2, `map_inputs_to_aspen()` connects
or disconnects the recycle and dummy streams. The three `.bkp` files are the starting points for each topology.

## Repository contents

| File | Purpose |
|---|---|
| `problem_setup_article.py` | Configuration hub and **entry point**: decision variables, bounds, MIDACO settings, mapping of the variables to Aspen, TEA and LCA objective calculation, constraints |
| `midaco_solver_article.py` | Sets up and runs MIDACO, with automatic recovery when the Aspen COM connection drops |
| `aspen_interface_article.py` | Interface to the Aspen simulation: sets the inputs, runs, re-initializes after failures or topology changes, checks convergence |
| `lca_engine_article.py` | openLCA IPC calls: computes the EF v3.1 single score of a product system with in-memory parameter overrides (`ParameterRedef`) |
| `Code_Library_Aspen.py` | Low-level Aspen Plus COM helper functions (open, run, connect/disconnect streams, save) |
| `simulations/*.bkp` | Aspen Plus V14 files of the three superstructure routes |

## Requirements

- Windows (the Aspen Plus COM interface is Windows-only)
- **Aspen Plus V14** (files saved with version 40.0), property method UNIQ-RK
- **openLCA 2.6.1** with the IPC server running on port 8080 (*Tools → Developer tools → IPC Server*)
- **MIDACO** solver for Python with a valid license. MIDACO is commercial software (trial and academic
  licenses are available at <https://www.midaco-solver.com>) and is not included in this repository.
- Python ≥ 3.11 (developed with Python 3.13) and the packages in `requirements.txt`:

```bash
pip install -r requirements.txt
```

`ccu_tailor` is developed by Daniel R. Sousa: <https://github.com/danielrsousa16/ccu_tailor> (MIT license).

## openLCA database

The LCA model was built in openLCA 2.6.1 with background data from **ecoinvent 3.11 (cut-off system model)**
and the **EF v3.1** impact assessment method, including its normalization and weighting set. The system
boundary is cradle-to-gate. Upstream processes are bio-ethanol from sugarcane, bio-EO production, captured CO₂,
green hydrogen from electrolysis and green methanol synthesis. Core processes are EC synthesis,
transesterification and the separation trains.

Because ecoinvent has a commercial license, the database is not included. To reproduce the LCA, the active
openLCA database must contain the following product systems, which the code looks up by name:

| Product system | Used for |
|---|---|
| `[1,1] or [1,0]` | Route 1 (CCU, parameterized) |
| `[0,0]` | Route 2 (CCU, parameterized) |
| `[0,1]` | Route 3 (CCU, parameterized) |
| `EC Fossil`, `DMC Fossil`, `MEG Fossil` | Fossil benchmarks (system expansion) |

The CCU product systems use these global parameters, which are overwritten at each evaluation with values
from the Aspen simulation:

| Parameter | Meaning |
|---|---|
| `p_elec_ec`, `p_steam_ec` | Electricity and steam per kg EC (EC synthesis) |
| `p_co2_ec`, `p_eo_ec` | CO₂ and EO consumed per kg EC |
| `p_elec_trans_full`, `p_steam_trans_full` | Electricity and steam per kg DMC (Route 3) |
| `p_metoh_trans_full`, `p_ec_trans_full` | Methanol and EC consumed per kg DMC (Route 3) |
| `p_elec_trans_meg`, `p_steam_trans_meg` | Electricity and steam per kg DMC (Route 2) |
| `p_ec_trans_meg`, `p_metoh_trans_meg` | EC and methanol consumed per kg DMC (Route 2) |

### Using the LCA coupling with another process

`lca_engine_article.py` does not depend on this case study. `calculate_product_system_single_score()` only
needs the name of a product system and a dictionary `{parameter_name: value}`. To link any parameterized Aspen
Plus flowsheet to openLCA:

1. In openLCA, define global parameters for the foreground exchanges and build the product system.
2. In your own version of `get_outputs_from_aspen()`, read the flows and duties from Aspen, compute the
   parameter values and call `calculate_product_system_single_score(product_system_name, parameters_dict, client)`.

The parameter overrides are applied in memory only, so the openLCA database is never modified.

## How to run

1. Install the requirements above.
2. Copy `midaco.py` and `midacopy.dll` (from your MIDACO download) into this folder.
3. Provide your MIDACO license key in one of two ways:
   - as an environment variable: `set MIDACO_KEY=your-key-here`, or
   - in a file `midaco_key.txt` in this folder (git ignores this file).
4. Start openLCA, open the database and start the IPC server on port 8080.
5. In `problem_setup_article.py`, set the starting file in `WORKING_FILE` and the MIDACO settings
   (for example `SEED`) if needed.
6. Run:

```bash
python problem_setup_article.py
```

MIDACO writes its history, Pareto front and solution files (`MIDACO_*.TXT`) and the optimal flowsheet
(`optimal.apw`) to the `simulations/` folder.

## Settings used in the article

The problem was solved in 10 independent runs with `SEED = 1, 2, …, 10`. The master Pareto front is the set of
non-dominated solutions over all feasible evaluations from all 10 runs.

| MIDACO setting | Value |
|---|---|
| `SEED` | 1 – 10 (one run per seed) |
| `EVALSTOP` (stop after N evaluations without improvement) | 250 |
| `MAX_EVAL` | 2500 |
| `MAX_TIME` | 3 h |
| `ANTS` / `KERNEL` | 500 / 10 |
| `ACCURACY` | 0.001 |
| `FOCUS`, `BALANCE` | 0 |

## Notes

- **Purity constraint sign (corrected after the article runs).** MIDACO treats inequality constraints as
  satisfied when g(x) ≥ 0. The runs reported in the article used `g = target_purity − purity`, which is the
  reversed sign. This did not affect the results: the product purities are fixed by design specs in the
  Aspen Plus flowsheets, so the purity constraints were always at g = 0 for converged simulations. The code in
  this repository uses the correct form, `g = purity − target_purity`.
- Non-converged simulations (Aspen `CVSTAT ≠ 0`) and Aspen crashes return a penalty of 10³⁰⁰ for each
  objective. These points were removed before the post-processing analyses.

## License

[TO DECIDE with supervisor: e.g. MIT, see the LICENSE file]

## Citation

If you use this code, please cite the article above (full reference and DOI will be added on publication).

## Contact

- Rita R. Rocha, Centro de Química Estrutural (CQE), Instituto Superior Técnico, Universidade de Lisboa: ritarnsrocha@tecnico.ulisboa.pt
- Pedro S. F. Mendes, Centro de Química Estrutural (CQE), Instituto Superior Técnico, Universidade de Lisboa: pedro.f.mendes@tecnico.ulisboa.pt
