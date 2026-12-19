"""Genera docs/API_CONTRATO.md directamente desde el OpenAPI de FastAPI."""
from __future__ import annotations
from pathlib import Path
from app.main import app

def generar()->Path:
    schema=app.openapi(); lines=["# Contrato API SOMBRA AI","","Contrato generado desde `app.openapi()`; fuente normativa: `/openapi.json`.","",f"Versión: `{schema.get('info',{}).get('version','')}`","", "## Endpoints", ""]
    for path,methods in sorted(schema["paths"].items()):
        for method,op in sorted(methods.items()):
            if method not in {"get","post","patch","put","delete"}:continue
            lines += [f"### `{method.upper()} {path}`","",op.get("summary",""),""]
            params=op.get("parameters",[])
            if params:
                lines += ["Parámetros:",""]
                for p in params:lines.append(f"- `{p['name']}` ({p.get('in','query')}, {'requerido' if p.get('required') else 'opcional'}): {p.get('description') or p.get('schema',{}).get('type','')}")
                lines.append("")
            body=op.get("requestBody",{}).get("content",{})
            if body:
                lines += ["Cuerpo:",""]
                for mime,content in body.items():
                    schema_ref=content.get("schema",{});example=content.get("example",schema_ref.get("examples"))
                    lines.append(f"- `{mime}`; esquema `{schema_ref.get('$ref',schema_ref.get('type','object'))}`.")
                    if example:lines += ["", "```json",__import__("json").dumps(example,ensure_ascii=False,indent=2),"```"]
                lines.append("")
            lines += ["Respuestas documentadas:",""]
            for code,response in op.get("responses",{}).items():lines.append(f"- `{code}`: {response.get('description','')}")
            lines.append("")
    destination=Path(__file__).resolve().parents[1]/"docs"/"API_CONTRATO.md";destination.parent.mkdir(parents=True,exist_ok=True);destination.write_text("\n".join(lines),encoding="utf-8");return destination
if __name__=="__main__":print(generar())
