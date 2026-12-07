"""
lca_engine_article.py - Dynamic openLCA Integration via olca-ipc (v2.x API)
"""
import olca_ipc as ipc
import olca_schema as o


def _find_descriptor_by_name(client: ipc.Client, model_type, name: str):
    """
    Finds an openLCA model descriptor by name, handling trailing/leading spaces.
    """
    descriptors = client.get_descriptors(model_type)
    target_clean = name.strip().lower()
    
    for d in descriptors:
        if d.name and d.name.strip().lower() == target_clean:
            return d
            
    for d in descriptors:
        if d.name and target_clean in d.name.strip().lower():
            return d
            
    return None


def calculate_product_system_gwp(
    product_system_name: str, 
    parameters_dict: dict = None,
    client: ipc.Client = None,
    port: int = 8080) -> float:
    """
    Calculates GWP for a target Product System with dynamic parameter overrides
    without modifying the persistent openLCA database.
    
    product_system_name: Name of the product system in openLCA
    parameters_dict: Dictionary of parameter names and values
    client: Active IPC client instance
    """
    if client is None:
        client = ipc.Client(port)

    # 1. Fetch Product System Reference
    ps_ref = _find_descriptor_by_name(client, o.ProductSystem, product_system_name)
    if not ps_ref:
        raise ValueError(f"Product System named '{product_system_name}' could not be found.")

    # 2. Get available Impact Methods and search for EF
    methods = client.get_descriptors(o.ImpactMethod)
    method_ref = None

    for m in methods:
        name_lower = m.name.lower()
        if "ef v3.1" in name_lower:
            method_ref = m
            break

    if not method_ref and len(methods) > 0:
        method_ref = methods[0]

    if not method_ref:
        raise ValueError("No impact assessment methods found in openLCA database.")

    # 3. Convert Python parameter dict to openLCA ParameterRedef objects
    param_redefs = []
    if parameters_dict:
        for param_name, param_val in parameters_dict.items():
            param_redefs.append(o.ParameterRedef(
                name=str(param_name),value=float(param_val)))

    # 4. Setup calculation using official o.Ref syntax and parameter redefinitions
    setup = o.CalculationSetup(target=o.Ref(
            ref_type=o.RefType.ProductSystem,
            id=ps_ref.id,),impact_method=o.Ref(
            ref_type=o.RefType.ImpactMethod,
            id=method_ref.id),
        parameters=param_redefs if param_redefs else None)

    # 5. Run calculation and wait
    result: ipc.Result = client.calculate(setup)
    result.wait_until_ready()

    # 6. Extract total impacts and find GWP
    impacts = result.get_total_impacts()
    gwp_value = None

    for i in impacts:
        if i.impact_category:
            cat_name = i.impact_category.name.lower()
            if "global warming" in cat_name or "climate change" in cat_name or "gwp" in cat_name:
                gwp_value = float(i.amount)
                break

    # 7. Clean up memory
    result.dispose()

    if gwp_value is None:
        raise RuntimeError("Could not locate a GWP/Climate Change indicator in the impact results.")

    return gwp_value



def calculate_product_system_single_score(
    product_system_name: str, 
    parameters_dict: dict = None,
    client: ipc.Client = None,
    port: int = 8080) -> float:
    """
    Calculates total EF 3.1 Single Score for a target Product System with dynamic parameter overrides.
    """
    if client is None:
        client = ipc.Client(port)

    # 1. Fetch Product System Reference
    ps_ref = _find_descriptor_by_name(client, o.ProductSystem, product_system_name)
    if not ps_ref:
        raise ValueError(f"Product System named '{product_system_name}' could not be found.")

    # 2. Get available Impact Methods and prefer EF v3.1 WITH weighting sets (avoid "no LT" versions)
    methods = client.get_descriptors(o.ImpactMethod)
    method_ref = None
    full_method = None
    nw_ref = None

    # Sort/Filter methods to prioritize exact EF v3.1 (default alloc) over "no LT"
    ef_methods = [m for m in methods if "ef v3.1" in m.name.lower() or "ef 3.1" in m.name.lower()]
    # Put methods without "no lt" first
    ef_methods.sort(key=lambda x: "no lt" in x.name.lower())

    for m in ef_methods:
        try:
            m_entity = client.get(o.ImpactMethod, m.id)
            if hasattr(m_entity, 'nw_sets') and m_entity.nw_sets:
                method_ref = m
                full_method = m_entity
                first_nw = m_entity.nw_sets[0]
                nw_id = getattr(first_nw, 'id', None)
                if nw_id:
                    nw_ref = o.Ref(ref_type=o.RefType.NwSet, id=nw_id)
                break
        except Exception:
            continue

    # Fallback if no specific EF method matched
    if not method_ref and len(methods) > 0:
        method_ref = methods[0]
        full_method = client.get(o.ImpactMethod, method_ref.id)
        if hasattr(full_method, 'nw_sets') and full_method.nw_sets:
            nw_ref = o.Ref(ref_type=o.RefType.NwSet, id=full_method.nw_sets[0].id)

    if not method_ref:
        raise ValueError("No valid impact assessment methods found in openLCA database.")

    # 3. Convert Python parameter dict to openLCA ParameterRedef objects
    param_redefs = []
    if parameters_dict:
        for param_name, param_val in parameters_dict.items():
            param_redefs.append(o.ParameterRedef(
                name=str(param_name), value=float(param_val)))

    # 4. Setup calculation with impact method AND nw_set
    setup = o.CalculationSetup(
        target=o.Ref(ref_type=o.RefType.ProductSystem, id=ps_ref.id),
        impact_method=o.Ref(ref_type=o.RefType.ImpactMethod, id=method_ref.id),
        nw_set=nw_ref if nw_ref else None,
        parameters=param_redefs if param_redefs else None
    )

    # 5. Run calculation and wait
    result: ipc.Result = client.calculate(setup)
    result.wait_until_ready()

    # 6. Extract Weighted Results / Single Score
    total_single_score = 0.0

    try:
        weighted_impacts = result.get_weighted_impacts()
        if weighted_impacts:
            for item in weighted_impacts:
                total_single_score += float(item.amount)
    except Exception:
        pass

    # Fallback: calculate sum directly from total impacts if weighting set is calculated automatically by method setup
    if total_single_score == 0.0:
        try:
            total_impacts = result.get_total_impacts()
            for item in total_impacts:
                total_single_score += float(item.amount)
        except Exception:
            pass

    # 7. Clean up memory
    result.dispose()

    return total_single_score