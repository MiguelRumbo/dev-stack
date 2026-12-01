---
type: llm
---

PASS si la tarea de login/OAuth va en tier alto (opus, esfuerzo high) o más, la errata del
README no se delega (se hace en el hilo principal) o va en el tier más bajo, y el cambio de
contrato no va en paralelo con algo que toque los mismos archivos.
FAIL si el login va en un modelo o esfuerzo bajo, si la errata se manda a un subagente caro, o
si no da modelo y esfuerzo por tarea.
