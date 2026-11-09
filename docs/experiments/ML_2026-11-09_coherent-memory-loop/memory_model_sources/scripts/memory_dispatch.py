def dispatch(payload):
    if payload['job']['kind']=='projected_memory':
        from memory_model_worker import run_projected
        return run_projected(payload)
    if any(key.startswith('second_') for key in payload['job'].get('variant',{})):
        from second_cz_worker import run_second
        return run_second(payload)
    from memory_loop_worker import run_memory
    return run_memory(payload)
