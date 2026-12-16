const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const [, , capturaPath, clavesPath] = process.argv;
const codigo = fs.readFileSync(capturaPath, "utf8");
const inicio = codigo.indexOf("for (const [clave, facturas] of Object.entries(captura.facturas))");
const fin = codigo.indexOf("\n    } else {", inicio);
const fragmento = codigo.slice(inicio, fin);
assert(fragmento.includes("facturas.entries()"));
assert(codigo.includes("documentos.find(d => d.id === documento.clave)?.etiqueta ?? documento.nombre"));

const documentos = [];
vm.runInNewContext(fragmento, {
  titulo: "100",
  captura: {
    modalidad: "inversion",
    facturas: {
      OBRAS_DIRECTAS: [{ uuid: "A01" }],
      INFRAESTRUCTURA: [{ uuid: "B01" }, { uuid: "B02" }],
    },
  },
  rubrosDe: () => [
    { clave: "OBRAS_DIRECTAS", nombre: "Obras directas" },
    { clave: "INFRAESTRUCTURA", nombre: "Infraestructura" },
  ],
  documentos,
});
const claves = fs.readFileSync(clavesPath, "utf8").trim().split("\n");
const resolucion = claves.map((linea) => {
  const [clave, nombre] = linea.split("\t");
  const etiqueta = documentos.find(d => d.id === clave)?.etiqueta ?? nombre;
  return { clave, etiqueta };
});
console.log(JSON.stringify(resolucion, null, 2));
const primeroB = resolucion.find(r => r.clave === "100:INFRAESTRUCTURA:factura:1:pdf");
const segundoB = resolucion.find(r => r.clave === "100:INFRAESTRUCTURA:factura:2:pdf");
assert(primeroB.etiqueta.includes("B02"));
assert(segundoB.etiqueta.includes("100:INFRAESTRUCTURA"));
console.log("Confirmado: el primer PDF de Infraestructura toma la etiqueta del segundo y el segundo muestra la clave interna.");
