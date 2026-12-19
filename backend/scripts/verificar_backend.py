"""Ejecuta pytest y reporta cobertura de CORE/MOVE con la biblioteca estándar."""
from __future__ import annotations
import sys,trace,linecache,tokenize
import pytest

def main()->int:
    tracer=trace.Trace(count=True,trace=False,ignoredirs=[sys.prefix,sys.base_prefix])
    result=tracer.runfunc(pytest.main,["-q"])
    results=tracer.results()
    print("\nCobertura de módulos críticos (líneas ejecutadas / ejecutables):")
    wanted=("app/services/clima.py","app/services/sol", "app/services/motor_solar.py","app/services/sombras.py","app/services/comodidad.py","app/services/ruteador.py")
    files=results.counts
    filenames={path for path,_line in files}
    for filename in sorted({f for f in filenames if any(f.replace('\\','/').endswith(w) for w in wanted)}):
        source=linecache.getlines(filename); statements={i for i,line in enumerate(source,1) if line.strip() and not line.lstrip().startswith(("#",'"""',"'''"))}; hit={line for (path,line),count in files.items() if path==filename and count>0}; pct=100*len(statements&hit)/max(1,len(statements));print(f"{filename}: {len(statements&hit)}/{len(statements)} líneas ejecutadas / no vacías ({pct:.1f}%)")
    results.write_results(show_missing=True,summary=False,coverdir="coverage-report")
    return int(result)
if __name__=="__main__":raise SystemExit(main())
