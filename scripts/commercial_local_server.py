#!/usr/bin/env python3
"""Panel comercial Novotec para pruebas LOCALES: nunca desplegar como servicio público.

Sin cookies, CORS ni rutas externas; API con token efímero de 256 bits y
Authorization: Bearer. Escucha solamente en 127.0.0.1. Datos ficticios únicamente.
"""
import argparse
from contextlib import closing
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from commercial_registry import connect, add, update, report, STATES, SOURCES

HTML = r"""<!doctype html>
<html lang="es-MX"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Novotec — Panel local de pruebas</title>
<style>
:root{font:16px/1.55 system-ui,Arial,sans-serif;background:#f4f6f9;color:#172339}
body{max-width:72rem;margin:auto;padding:1rem}
section{margin:1rem 0;padding:1.2rem;background:white;border:1px solid #bac8d8;border-radius:.6rem}
label{display:block;font-weight:650;margin-top:.8rem}
input,select,button{font:inherit;padding:.6rem;max-width:100%;border-radius:.3rem}
input,select{border:1px solid #526174;width:min(100%,26rem);box-sizing:border-box}
button{color:white;background:#154da9;border:0;cursor:pointer;margin-top:.9rem}
:focus-visible{outline:3px solid #cf6800;outline-offset:3px}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.6rem;border-bottom:1px solid #cbd5e1}
.overflow{overflow-x:auto}.notice{border-left:5px solid #9c4e04;padding:.6rem;background:#fff3d9}
</style></head><body><main>
<h1>Novotec — panel comercial local de pruebas</h1>
<p class="notice"><strong>SOLO ENTORNO LOCAL.</strong> No introducir datos reales de clientes. No es el panel de Contabo ni el sitio público.</p>
<section aria-labelledby="authheading"><h2 id="authheading">Acceso de prueba</h2>
<form id="access"><label for="token">Token temporal que muestra la terminal</label>
<input id="token" type="password" autocomplete="off" spellcheck="false" required>
<p><button type="submit">Acceder a los datos ficticios</button></p></form></section>
<section aria-labelledby="newheading"><h2 id="newheading">Registrar oportunidad ficticia</h2>
<form id="newform">
<label for="origin">Origen confirmado</label><select id="origin" required>
<option value="">Seleccione</option><option value="whatsapp">WhatsApp</option><option value="telefono">Teléfono</option>
<option value="formulario">Formulario</option><option value="google_business">Google Business</option>
<option value="referido">Referido</option><option value="otro">Otro</option></select>
<label for="service">Servicio (sin datos personales)</label><select id="service" required>
<option value="">Seleccione</option><option value="optimizacion-windows">Optimización Windows</option>
<option value="reparacion-laptop">Reparación laptop</option><option value="reparacion-pc">Reparación PC</option>
<option value="ssd">Instalación SSD</option><option value="otro">Otro</option></select>
<p><button type="submit">Registrar contacto ficticio</button></p></form></section>
<section aria-labelledby="editheading"><h2 id="editheading">Actualizar estado</h2><form id="editform">
<label for="opportunity">Oportunidad</label><select id="opportunity" required><option value="">Sin datos</option></select>
<label for="status">Nuevo estado</label><select id="status" required>
<option value="">Seleccione</option><option value="contactado">Contactado</option><option value="cotizado">Cotizado</option>
<option value="ganado">Ganado</option><option value="perdido">Perdido</option></select>
<label for="quoted">Importe cotizado MXN (opcional)</label>
<input id="quoted" type="number" min="0" max="10000000" step=".01" inputmode="decimal">
<label for="paid">Importe cobrado MXN (opcional)</label>
<input id="paid" type="number" min="0" max="10000000" step=".01" inputmode="decimal">
<p><button type="submit">Guardar cambio ficticio</button></p></form></section>
<p id="feedback" role="status" aria-live="polite" aria-atomic="true">Ingrese el token temporal para comenzar.</p>
<section aria-labelledby="overview"><h2 id="overview">Resumen de prueba</h2><p id="totals">Sin datos cargados.</p>
<div class="overflow"><table><caption>Oportunidades ficticias registradas en base de prueba</caption>
<thead><tr><th scope="col">ID</th><th scope="col">Origen</th><th scope="col">Servicio</th><th scope="col">Estado</th><th scope="col">Cotizado</th><th scope="col">Cobrado</th></tr></thead>
<tbody id="rows"><tr><td colspan="6">Sin datos cargados.</td></tr></tbody></table></div></section>
</main><script>
"use strict";
(()=>{
let token="";
const $=id=>document.getElementById(id);
const say=text=>$("feedback").textContent=text;
const money=c=>(c/100).toFixed(2)+" MXN";
async function api(path,method="GET",body){
 const res=await fetch(path,{method,cache:"no-store",headers:{"Authorization":"Bearer "+token,...(body?{"Content-Type":"application/json"}:{})},body:body?JSON.stringify(body):undefined});
 const result=await res.json();if(!res.ok)throw Error(result.error||"Error de acceso");return result;
}
async function reload(){
 const [rows,summary]=await Promise.all([api("/api/opportunities"),api("/api/report")]);
 const sel=$("opportunity"),selected=sel.value;sel.replaceChildren();
 const tbody=$("rows");tbody.replaceChildren();
 for(const row of rows.items){
  const opt=document.createElement("option");opt.value=row.id;opt.textContent=row.id.slice(0,9)+" "+row.service+" ("+row.status+")";sel.append(opt);
  const tr=document.createElement("tr");
  for(const text of [row.id.slice(0,9),row.origin,row.service,row.status,money(row.quoted_cents),money(row.paid_cents)]){
   const td=document.createElement("td");td.textContent=text;tr.append(td);
  }tbody.append(tr);
 }
 if(!rows.items.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.textContent="Sin oportunidades.";tr.append(td);tbody.append(tr);}
 if(rows.items.some(x=>x.id===selected))sel.value=selected;
 $("totals").textContent="Oportunidades: "+rows.items.length+". Cotizadas: "+summary.cotizado.count+
 ". Ganadas: "+summary.ganado.count+". Ingreso cobrado: "+summary.total_paid_mxn+" MXN.";
}
$("access").addEventListener("submit",async e=>{
 e.preventDefault();token=$("token").value.trim();$("token").value="";
 try{await reload();say("Acceso local autorizado. Puede registrar oportunidades ficticias.");}
 catch(err){token="";say("Acceso rechazado: "+err.message);}
});
$("newform").addEventListener("submit",async e=>{
 e.preventDefault();try{const result=await api("/api/opportunities","POST",{origin:$("origin").value,service:$("service").value});
 await reload();$("opportunity").value=result.id;say("Contacto ficticio registrado.");$("newform").reset();}
 catch(err){say("No se registró: "+err.message);}
});
$("editform").addEventListener("submit",async e=>{
 e.preventDefault();try{const id=$("opportunity").value;await api("/api/opportunities/"+encodeURIComponent(id),"PATCH",{
 status:$("status").value,quoted:$("quoted").value||null,paid:$("paid").value||null});
 await reload();$("opportunity").value=id;say("Registro ficticio actualizado.");$("editform").reset();}
 catch(err){say("No se actualizó: "+err.message);}
});
})();
</script></body></html>"""

class Server(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, addr, dbpath, token):
        super().__init__(addr, Handler)
        self.dbpath = dbpath
        self.token = token

class Handler(BaseHTTPRequestHandler):
    server_version = "NovotecLocalDemo/1.0"
    sys_version = ""
    def log_message(self, fmt, *args):
        # No registrar tokens ni rutas solicitadas en el prototipo.
        pass

    def reply(self, status, content, mimetype="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mimetype)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, data):
        self.reply(status, json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def reject(self, status, message):
        self.json(status, {"error": message})

    def guard(self):
        host = self.headers.get("Host", "")
        if host not in ("127.0.0.1", "localhost", f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
            self.reject(403, "Host no permitido")
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}"):
            self.reject(403, "Origen no permitido")
            return False
        return True

    def authorized(self):
        supplied = self.headers.get("Authorization", "")
        if not secrets.compare_digest(supplied, "Bearer " + self.server.token):
            self.reject(401, "Token incorrecto o ausente")
            return False
        return True

    def run_db(self, callback):
        with closing(connect(self.server.dbpath)) as db:
            return callback(db)

    def do_GET(self):
        if not self.guard(): return
        path = urlsplit(self.path).path
        if path == "/":
            self.reply(200, HTML.encode("utf-8"), "text/html; charset=utf-8")
            return
        if not self.authorized(): return
        try:
            if path == "/api/report":
                self.json(200, self.run_db(report))
            elif path == "/api/opportunities":
                def list_items(db):
                    rows = db.execute("SELECT id,origin,service,status,quoted_cents,paid_cents FROM opportunities ORDER BY created_at DESC, id DESC LIMIT 500").fetchall()
                    return {"items":[dict(zip(("id","origin","service","status","quoted_cents","paid_cents"),row)) for row in rows]}
                self.json(200,self.run_db(list_items))
            else: self.reject(404,"Ruta no encontrada")
        except (ValueError, PermissionError) as exc:
            self.reject(400,str(exc))

    def do_POST(self):
        self._modify("POST")

    def do_PATCH(self):
        self._modify("PATCH")

    def _modify(self, method):
        if not self.guard() or not self.authorized(): return
        path = urlsplit(self.path).path
        if (method == "POST" and path != "/api/opportunities") or (
            method == "PATCH" and not path.startswith("/api/opportunities/")):
            self.reject(404,"Ruta no encontrada");return
        if self.headers.get("Content-Type","").split(";")[0].strip() != "application/json":
            self.reject(415,"Solo application/json");return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size < 2 or size > 4096: raise ValueError("Tamaño de solicitud inválido.")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError("Objeto JSON requerido.")
            if method=="POST":
                if set(data)!={"origin","service"}:raise ValueError("Campos no permitidos.")
                if not isinstance(data["origin"],str) or not isinstance(data["service"],str):
                    raise ValueError("Origen y servicio deben ser texto.")
                oid=self.run_db(lambda db:add(db,data["origin"],data["service"]))
                self.json(201,{"id":oid})
            else:
                if set(data)!={"status","quoted","paid"}:raise ValueError("Campos no permitidos.")
                if not isinstance(data["status"],str):raise ValueError("Estado inválido.")
                for key in ("quoted","paid"):
                    if data[key] is not None and not isinstance(data[key],str):
                        raise ValueError("Importes deben ser texto decimal.")
                oid=path.removeprefix("/api/opportunities/")
                if len(oid)!=32 or not all(c in "0123456789abcdef" for c in oid):
                    raise ValueError("ID inválido.")
                self.run_db(lambda db:update(db,oid,data["status"],data["quoted"],data["paid"]))
                self.json(200,{"updated":True})
        except (ValueError, json.JSONDecodeError) as exc:
            self.reject(400,str(exc))

def main():
    parser=argparse.ArgumentParser(description="Solo demostración LOCAL con base aislada y ficticia.")
    parser.add_argument("--db",required=True,help="Base comercial exclusiva de PRUEBAS; nunca base histórica")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    if args.port < 1024 or args.port > 65535:parser.error("Puerto fuera de rango (1024-65535).")
    dbpath=Path(args.db).expanduser().absolute()
    with closing(connect(dbpath)):
        pass
    token=secrets.token_urlsafe(32)
    server=Server(("127.0.0.1",args.port),dbpath,token)
    print("DEMOSTRACIÓN LOCAL: NO INTRODUZCA CLIENTES REALES.",flush=True)
    print(f"Abra http://127.0.0.1:{args.port}/ en esta computadora.",flush=True)
    print("Token temporal (NO compartir): "+token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=="__main__":
    main()
