"""Bounded Python syntax checking: compile only; never execute code."""
def check_python_syntax(code):
    if not isinstance(code,str) or not code.strip():
        return {'ok':False,'error':'Python code khali hai.'}
    if len(code.encode('utf-8'))>12000:
        return {'ok':False,'error':'Code 12000 bytes se bara hai.'}
    try:
        compile(code,'<submitted code>','exec',dont_inherit=True)
    except (SyntaxError,ValueError,OverflowError) as exc:
        if isinstance(exc,SyntaxError):
            return {'ok':False,'error':exc.msg,'line':exc.lineno,'column':exc.offset}
        return {'ok':False,'error':'Code ki syntax check nahin ho saki.'}
    return {'ok':True,'message':'Python syntax is valid; the code was not executed or behavior-tested.'}
