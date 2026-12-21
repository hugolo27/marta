= Estado actual y hoja de ruta

#table(
  columns: (10%, 60%, 30%),
  align: (left, left, left),
  table.header([*Fase*], [*Qué cubre*], [*Estado*]),
  [1], [Área de estudio, dataset Sentinel-2+MapBiomas, U-Net, baseline RF, comparación temporal, Seg-Grad-CAM; validación independiente de la detección de cambio], [Implementada con la U-Net; referencia de 2023 interpretada (640 puntos): 75,5 % con la definición del proyecto y 97,5 % con la nacional en el área del proyecto; repetición ciega de 2023 hecha (89,8 % de coincidencia); falta la referencia de 2019],
  [2], [Altura de dosel (inferencia) + calibración GEDI L4A + carbono/CO2; candidato con SAR (Sentinel-1, PALSAR-2) a confirmar con el tutor], [Propuesta, sin implementar],
  [3], [Validación (ecuaciones alométricas y/o datos de campo)], [Pendiente],
  [4], [Demo de auditoría (Corazón Verde del Chaco) + prototipo integrado], [Pendiente],
  [5 #footnote[Extensión propuesta por el tutor en conversación; no forma parte de la metodología de 6 fases originalmente documentada.]],
  [Modelo predictivo: CA-Markov vs. deep learning espaciotemporal],
  [Solo planning, confirmada como obligatoria por el tutor],
)

Este capítulo se amplía a medida que cada fase se completa -- ver el capítulo de
resultados correspondiente para el detalle técnico de cada una.
