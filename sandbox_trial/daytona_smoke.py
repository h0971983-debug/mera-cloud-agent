"""One fixed sandbox smoke test. Not connected to the web app or agent.
Requires DAYTONA_API_KEY in the process environment; never send it into the VM.
The sandbox is network-blocked, time-limited, and deleted after the test.
"""
import os

CODE = 'print("Sandbox test: 7 + 5 =", 7 + 5)'
EXPECTED = 'Sandbox test: 7 + 5 = 12'

def run(client, params_type):
    params = params_type(language='python', public=False, network_block_all=True,
                         ttl_minutes=5, auto_stop_interval=2,
                         auto_delete_interval=0, ephemeral=True,
                         labels={'purpose': 'agent-smoke-test'})
    sandbox = None
    try:
        sandbox = client.create(params, timeout=60)
        response = sandbox.process.code_run(CODE, timeout=20)
        if response.exit_code != 0 or response.result.strip() != EXPECTED:
            raise RuntimeError('Sandbox returned an unexpected test result')
        return EXPECTED
    finally:
        if sandbox is not None:
            client.delete(sandbox, timeout=60, wait=True)

def main():
    if not os.environ.get('DAYTONA_API_KEY'):
        print('DAYTONA_API_KEY not configured. No sandbox was created.')
        return 2
    from daytona import Daytona, CreateSandboxFromSnapshotParams
    try:
        result = run(Daytona(), CreateSandboxFromSnapshotParams)
        print(result)
        print('Sandbox deletion confirmed.')
        return 0
    except Exception as exc:
        # Do not print API responses or exception text: they may include credentials.
        print('Test failed:', type(exc).__name__)
        print('Check Daytona dashboard for a leftover sandbox; TTL is set to 5 minutes when supported.')
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
