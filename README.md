# [FILL IN: Article title]

Code used for the multi-objective (economic + environmental) optimization of a CO₂ utilization
superstructure for ethylene carbonate (EC), dimethyl carbonate (DMC) and monoethylene glycol (MEG)
production, presented in:

> [FILL IN: Authors. Title. Journal, Year. DOI]

The framework couples:

- **Aspen Plus** – rigorous process simulation of the superstructure (via the COM interface)
- **MIDACO** – mixed-integer evolutionary solver (multi-objective)
- **ccu_tailor** – techno-economic assessment (TEA): equipment costing, utilities, profit
- **openLCA** – life cycle assessment, EF 3.1 single score (via the openLCA IPC server)

Objectives: **(1) maximize profit** (minimized as −profit) and **(2) minimize the EF 3.1 single score**.
Constraints: product purities (DMC, MEG, EC).

## Repository contents

| File | Purpose |
|---|---|
| `problem_setup_article.py` | Configuration hub and **entry point**: decision variables, bounds, MIDACO settings, mapping of variables to Aspen, TEA and LCA objective calculation, constraints |
| `midaco_solver_article.py` | Sets up and runs MIDACO, including automatic recovery if the Aspen COM connection drops |
| `aspen_interface_article.py` | Wrapper around the Aspen simulation: sets inputs, runs, re-initializes, checks convergence |
| `lca_engine_article.py` | openLCA IPC calls: computes the EF 3.1 single score of a product system with parameter overrides |
| `Code_Library_Aspen.py` | Low-level Aspen Plus COM helper functions (open, run, connect/disconnect streams, save) |
| `simulations/new_[0,0].bkp`, `new_[0,1].bkp`, `new_[1,0].bkp` | Aspen Plus V14 files of the three superstructure cases |

### Superstructure cases

The two binary decision variables (DP1, DP2) select the route:

| Case | Route | Products |
|---|---|---|
| `[0,0]` | [FILL IN] | DMC + MEG |
| `[0,1]` | [FILL IN] | DMC + MEG |
| `[1,0]` | [FILL IN] | EC |

## Requirements

- Windows (Aspen Plus COM interface)
- **Aspen Plus V14** (files saved with version 40.0)
- **openLCA 2.x** with the IPC server running on port 8080 (Tools → Developer tools → IPC Server)
- **MIDACO** solver for Python with a valid license (commercial; trial/academic licenses available at
  <https://www.midaco-solver.com>). Not included in this repository.
- Python ≥ 3.11 (developed with Python 3.13) and the packages in `requirements.txt`:

```bash
pip install -r requirements.txt
```

`ccu_tailor` is developed by Daniel R. Sousa: <https://github.com/danielrsousa16/ccu_tailor> (MIT license).

## openLCA database

The LCA objective calls the following product systems by name, which must exist in the active openLCA
database together with the EF 3.1 method (with a normalization & weighting set):

| Product system | Used for |
|---|---|
| `[0,0]`, `[0,1]`, `[1,1] or [1,0]` | CCU routes (parameterized) |
| `EC Fossil`, `DMC Fossil`, `MEG Fossil` | Fossil benchmarks (system expansion) |

The CCU product systems use these global parameters, which are overwritten at each evaluation with
values from the Aspen simulation:
`p_elec_ec`, `p_steam_ec`, `p_co2_ec`, `p_eo_ec`, `p_elec_trans_full`, `p_steam_trans_full`,
`p_metoh_trans_full`, `p_ec_trans_full`, `p_elec_trans_meg`, `p_steam_trans_meg`, `p_ec_trans_meg`,
`p_metoh_trans_meg`.

The database is not included because the background data come from [FILL IN: e.g. ecoinvent 3.x], which
is under a commercial license. [FILL IN: description of the foreground processes, or a pointer to the
article's Supplementary Information where the inventory is given.]

## How to run

1. Install the requirements above.
2. Copy `midaco.py` and `midacopy.dll` (from your MIDACO download) into this folder.
3. Provide your MIDACO license key, either:
   - as an environment variable: `set MIDACO_KEY=your-key-here`, or
   - in a file `midaco_key.txt` in this folder (it is ignored by git).
4. Start openLCA, open the database and start the IPC server on port 8080.
5. In `problem_setup_article.py`, choose the starting case in `WORKING_FILE`
   (`new_[0,0].bkp`, `new_[0,1].bkp` or `new_[1,0].bkp`) and, if needed, the MIDACO settings (`SEED`, `MAX_EVAL`, ...).
6. Run:

```bash
python problem_setup_article.py
```

MIDACO writes its history, Pareto front and solution files (`MIDACO_*.TXT`) and the optimal flowsheet
(`optimal.apw`) to the `simulations/` folder.

## Settings used in the article

| Setting | Value |
|---|---|
| Evaluations per run (`MAX_EVAL`) | [FILL IN, code default 2500] |
| Max time (`MAX_TIME`) | [FILL IN, code default 3 h] |
| Seeds (`SEED`) | [FILL IN] |
| Ants / Kernel | [FILL IN, code default 500 / 10] |
| Bounds | see `LOWER_BOUNDS` / `UPPER_BOUNDS` in `problem_setup_article.py` |

## Notes

- **Purity constraint sign (corrected after publication).** MIDACO treats inequality constraints as
  satisfied when g(x) ≥ 0. The runs reported in the article used `g = target_purity − purity`, i.e. the
  reversed sign. This did not affect the results: the product purities are fixed by design specs in the
  Aspen Plus flowsheets, so the purity constraints were always at g = 0 for converged simulations. The
  code in this repository uses the correct form, `g = purity − target_purity`.

## License

[FILL IN: e.g. MIT, agree with your supervisor and add a LICENSE file]

## Citation and contact

If you use this code, please cite the article above.
Contact: [FILL IN: name, institution, e-mail]
