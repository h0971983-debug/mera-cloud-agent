"""Owner-confirmed, network-blocked disposable Python run (no app secrets)."""
def run_python(client, params_type, code):
    if not isinstance(code,str) or not code.strip() or len(code.encode('utf-8'))>12000:
        raise ValueError('Python code 1 se 12000 bytes tak hona chahiye.')
    params=params_type(language='python',public=False,network_block_all=True,
                       ttl_minutes=5,auto_stop_interval=2,auto_delete_interval=0,
                       ephemeral=True,labels={'purpose':'agent-python-run'})
    sandbox=None
    try:
        sandbox=client.create(params,timeout=60)
        response=sandbox.process.code_run(code,timeout=20)
        return {'output':str(response.result or '')[:12000],
                'exit_code':int(response.exit_code)}
    finally:
        if sandbox is not None:
            client.delete(sandbox,timeout=60,wait=True)
