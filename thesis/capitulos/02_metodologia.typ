= Metodología

== Áreas de estudio

- *AOI del caso de estudio*: Corazón Verde del Chaco (VCS 2611), ~20.589 ha -- el
  proyecto REDD+ real y registrado que la demo de auditoría (Fase 4) compara contra lo
  observado por satélite.
- *Huella de muestreo*: 3 departamentos del Chaco paraguayo (Alto Paraguay, Boquerón,
  Presidente Hayes), ~24 millones de ha -- necesaria porque el AOI por sí solo no
  contiene ni un píxel de la clase "cultivo".
- *3 sub-áreas held-out* (Filadelfia, Bahía Negra, Pozo Colorado) -- excluidas de todo
  entrenamiento, reservadas para probar generalización geográfica real, no solo
  desempeño dentro del AOI.

== Construcción del dataset

Sentinel-2 L2A (10m, 12 bandas + NDVI; B10 no está en L2A) emparejado con etiquetas MapBiomas Chaco (30m): cada
píxel de MapBiomas corresponde a un bloque de 3×3 píxeles de Sentinel-2. La relación es
exacta de norte a sur; de este a oeste es aproximada, porque MapBiomas usa una grilla en
grados (0,000269°) que en el Chaco mide 27 a 28 m de ancho. Para cada año se arman dos compuestos de mediana sin nubes: época
seca (junio a septiembre) y época húmeda (enero a abril del mismo año). Cada ejemplo guarda
una ventana de 33×33 píxeles (~330m de lado) con los 26 canales (13 secos y 13 húmedos); la
CNN operativa usa el bloque central de 3×3, la unidad de alineación original. Se sortean
1.000 puntos por clase y por año (2019 y 2023), estratificados sobre MapBiomas: 5.993
ejemplos después de los controles de calidad. Tres clases por fecha: bosque / pasto / cultivo (código
MapBiomas 15 específicamente = pastura real, no confundir con pastizal natural).
"Desmonte" no es una clase que el modelo prediga directamente -- se deriva comparando la
clasificación de un mismo punto entre dos fechas (bosque → no-bosque).

*Hallazgo metodológico central: la fuga espacial.* Cada patch cubre 330m en el terreno.
Dos patches cuyos centros están a menos de esa distancia pueden solaparse físicamente --
si uno cae en `train` y el otro en `test`, el modelo se evalúa parcialmente sobre datos
que ya vio. Esto apareció dos veces, por dos rutas distintas (dentro de un mismo período,
y entre 2019 y 2023), y corregir cada ocurrencia cambió la conclusión de la comparación
RF vs. CNN. El chequeo final (`enforce_spatial_buffer()`) es un paso obligatorio y
automático del pipeline, no una verificación manual puntual.

*Partición por bloques medidos.* Los ejemplos se reparten en entrenamiento, validación y
test (70/15/15) por bloques espaciales completos, con una sola asignación para los dos años.
El lado del bloque sale de semivariogramas del NDVI y de la clase de MapBiomas: el mayor
alcance práctico medido, redondeado hacia arriba, da 6 km
@roberts2017crossvalidation @valavi2019blockcv. Todos los puntos de un bloque van al mismo
grupo sin importar su clase, y el armado se detiene si alguna clase queda con menos del
10 % de sus puntos en validación o en test.

== Los dos modelos

- *Random Forest* (baseline): mira solo el píxel central, valores espectrales puros --
  sin noción de vecindad espacial.
- *CNN* (candidata, `SmallCNN`): 3 bloques convolucionales chicos, arquitectura propia,
  no un backbone pre-entrenado -- necesita justificar su complejidad extra con datos
  propios, y mantiene legible una futura capa de interpretabilidad (Grad-CAM). Recibe el
  bloque de 3×3 píxeles con sus vecinos inmediatos.

*Normalización de la entrada de la CNN.* Las bandas vienen como reflectancia por 10.000
(valores de ~70 a ~4.700) y el NDVI va de −0,3 a 0,9, así que sin escalar el NDVI casi no
pesa en la primera capa. Cada canal se estandariza con la media y el desvío del grupo de
entrenamiento, que quedan guardados con los pesos del modelo; el Random Forest no lo
necesita, porque sus cortes no dependen de la escala.

*Criterio de comparación, fijado antes de entrenar*: ambos modelos se entrenan y evalúan
5 veces con semillas distintas; la CNN solo cuenta como ganadora si su F1 macro promedio
supera al de Random Forest en más de una desviación estándar combinada entre ambas
distribuciones de corridas.

=== Hiperparámetros finales

#table(
  columns: (auto, auto, auto, 1fr),
  align: (left, left, center, left),
  table.header([*Modelo*], [*Parámetro*], [*Valor*], [*Por qué*]),
  [RF], [entrada], [seca + húmeda], [Elegida en validación frente a solo seca],
  [RF], [`n_estimators`], [500], [Elegido en validación entre 300, 400 y 500],
  [RF], [`max_depth`], [sin límite], [No es riesgoso en un forest -- la reducción de
    varianza viene de promediar árboles, no de podar],
  [CNN], [entrada], [3×3, seca + húmeda], [Elegida en validación frente a 3×3 seca],
  [CNN], [arquitectura], [32→64→128], [Red chica y propia, no un backbone pre-entrenado],
  [CNN], [batch size], [32], [Elegido en validación entre 8, 16, 32 y 64],
  [CNN], [learning rate], [0,0001], [Elegido en validación entre 0,0001, 0,0003 y 0,001, alrededor del default de Adam @kingma2014adam],
  [CNN], [dropout], [0,3], [Elegido en validación entre 0,3 y 0,6],
  [CNN], [épocas / paciencia], [100 / 10], [Corta tras 10 épocas sin mejora en validación],
)

Las variantes y los hiperparámetros se eligen en el split de validación, con una grilla
completa por variante, 5 semillas por configuración y reglas escritas antes de puntuar,
cuyo texto queda registrado en MLflow con su huella SHA-256. Si el valor elegido cae en el
borde de la grilla, ese eje se extiende un paso. Entre variantes, la más simple (solo época
seca) se mantiene salvo que otra la supere por más de la desviación estándar combinada. El
test se evalúa una sola vez, con lo ya elegido; el detalle está en los resultados de
Fase 1. En todo el trabajo, la dispersión entre semillas se reporta como desvío muestral.

== Segmentación con U-Net

Con la entrada de 3×3, la CNN tenía 100.707 pesos para 234 números de entrada, un modelo
demasiado grande para lo que ve. Para aprovechar el contexto espacial sin perder la
correspondencia píxel a píxel con las etiquetas de MapBiomas, el clasificador con contexto pasa a
ser una U-Net @ronneberger2015unet que segmenta: recibe un recorte de imagen y devuelve una
clase por píxel, y se evalúa con el coeficiente Dice @dice1945measures: dos veces las celdas
en que coinciden su mapa y el de referencia, dividido por la suma de las celdas de esa clase en
cada uno. El objetivo de comparar un clasificador
con contexto espacial contra uno por píxel no cambia: el Random Forest sigue como referencia.

*Recortes.* Cada ejemplo es un recorte de 192×192 píxeles de Sentinel-2 (1,92 km de lado) con
los 26 canales, más el mapa de MapBiomas del mismo terreno (64×64 a 30 m). La imagen queda en
su grilla UTM original, con bordes en múltiplos de 30 m; las etiquetas se llevan a esa grilla
tomando el píxel de MapBiomas bajo el centro de cada celda de 30 m. Hacerlo al revés deformaría
todas las reflectancias. Se verificó en 5 recortes: 20 de 20 píxeles de imagen y 30 de 30
etiquetas coinciden con las fuentes, y los bordes de MapBiomas caen sobre los bordes visibles de
lotes y cortinas de bosque. Los recortes de 96 y 48 píxeles salen del centro del de 192. Se
extrajeron 1.940 recortes (2019 y 2023, centrados por igual en las tres clases), con el recorte
entero fuera de las regiones reservadas.

*Medición a 30 m.* La U-Net predice a 10 m, pero sus probabilidades se promedian en cada bloque
de 3×3 y tanto el entrenamiento como la evaluación se hacen a 30 m, la resolución real de la
etiqueta. Los píxeles de clases fuera de las tres (agua, pastizal natural, urbano) no cuentan
ni al entrenar ni al medir, como los píxeles _void_ de Cityscapes @cordts2016cityscapes. Al
clasificar el AOI no se enmascaran: el modelo responde bosque, pasto o cultivo en todas partes,
y eso queda declarado como limitación (son el 0,6 % de las celdas de entrenamiento). El
Random Forest clasifica cada celda de 30 m con el promedio de su bloque de 3×3 y se mide sobre
las mismas celdas.

*De dónde sale cada valor.* Ninguno se elige a ojo: cada uno tiene una fuente, una medición o
una razón geométrica.

#table(
  columns: (auto, auto, 1fr),
  align: (left, left, left),
  table.header([*Valor*], [*Elección*], [*Base*]),
  [Tamaño del recorte], [48, 96 o 192 px, elegido en validación], [Múltiplo de 3 (grilla de MapBiomas) y de 16 (cuatro reducciones); trabajos con Sentinel-2 usan hasta 512 px @john2022attention],
  [Niveles, filtros, bloques], [reducir hasta que el mapa quede en 4 px; 32 filtros que se duplican], [nnU-Net @isensee2021nnunet],
  [Pérdida], [entropía cruzada + Dice], [@isensee2021nnunet @milletari2016vnet],
  [Optimizador y `lr`], [Adam; 0,0001 a 0,001], [@kingma2014adam @john2022attention],
  [Dropout], [ninguno], [@isensee2021nnunet @john2022attention],
  [Aumento de datos], [giros de 90° y espejos], [@isensee2021nnunet],
  [Paciencia, tamaños de validación y test, cantidad de recortes], [medidos en un estudio piloto], [@prechelt1998early @xu2018splitting @ning2020training],
  [Regla de borde], [si gana un extremo de la grilla, se prueba un paso más (×3 en `lr`, ×2 en lote)], [@godbole2023tuning; el tamaño del paso es convención],
  [Semillas y regla], [5 semillas; gana si supera por más que el desvío combinado], [Varias semillas por @henderson2018deep, que advierte que 5 puede no alcanzar: el 5 es convención; la regla equivale a una _d_ de Cohen mayor que 1 @cohen2013statistical],
  [Explicaciones], [Grad-CAM para segmentación], [@vinogradova2020segcam],
)

*Estudio piloto.* Antes de elegir nada, un piloto con reglas registradas de antemano mide lo
que la literatura no fija. Primero se aparta el 20 % de los bloques de 6 km como reserva para
test, que el piloto no lee. Con el resto se entrenan seis U-Net de prueba sin corte temprano y
se mide: cuántas épocas sin mejora conviene esperar antes de cortar; cuántos bloques necesitan
validación y test para que su nota varíe menos que el ruido entre semillas (por _bootstrap_
sobre bloques, porque los píxeles de un mismo bloque se parecen); si 1.940 recortes alcanzan
(curva de aprendizaje); y cuántas celdas necesita cada árbol del Random Forest. Los modelos del
piloto se descartan. La regla de proporciones fija (como 70/15/15) no tiene respaldo en la
literatura para este caso @xu2018splitting @joseph2022optimal; por eso se mide.

*Resultado del piloto.* Cada corrida de 100 épocas a 96 px tardó 18 minutos en el M4. El
ruido entre semillas fue 0,0039 de Dice macro. Tres corridas alcanzaron su mejor época en las
últimas diez, así que el tope sube a 300 épocas; la paciencia medida es 20. Validación necesita
390 bloques. Test necesitaría más de 400 y la reserva tiene 196: se usan todos y se reporta su
precisión (0,0099). La curva de aprendizaje (0,792, 0,803, 0,815 y 0,825 con el 25, 50, 75 y
100 % de los recortes) sigue subiendo, unos 0,016 por cada vez que se duplican los datos, sin
meseta visible al ajustar una ley de potencia inversa @figueroa2012predicting. Por la regla
registrada, se descargan más recortes antes de la selección. La regla del piloto pedía
que cada clase tuviera al menos el 10 % de sus recortes en validación y en test; ese umbral no
tiene fuente, así que la partición final se sortea de nuevo: de 100 sorteos de bloques
@valavi2019blockcv se elige el que deja la proporción de celdas de cada clase en validación más
cerca de la proporción general, es decir, una partición estratificada por clase
@kohavi1995study. Se cuentan celdas y no la clase del centro del recorte, porque el Dice se
calcula sobre celdas y un recorte centrado en cultivo suele ser en su mayoría otra clase.

*Sensibilidad del piloto y segunda tanda.* La proporción 80/20 con la que el piloto separó
entrenamiento y validación no tiene fuente. Por eso el piloto se repitió con 50/50, 90/10 y 95/5
sobre los mismos recortes: son, junto con 80/20, las particiones en 2, 5, 10 y 20 partes que
compara #cite(<kohavi1995study>, form: "prose"). Las cuatro dicen que faltan recortes; la
paciencia (17 a 24), el tope de épocas (100 o 300) y la muestra del Random Forest (25.000 a
200.000 celdas) se mueven, así que se mantienen las del 80/20 y se informa el rango. La cantidad
inicial de 2.000 recortes tampoco tenía fuente: se fija midiendo con la curva de aprendizaje
@ning2020training. Se descargó una segunda tanda y quedaron 3.852 recortes, 687 de ellos en la
reserva de test (333 bloques). El Random Forest a 30 m llegó a 0,821 con 25.000 celdas por
árbol, cerca de la mejor U-Net del piloto (0,827).

*Separación entre particiones.* Los bloques de 6 km evitan que un mismo bloque caiga en dos
particiones, pero dos recortes de bloques vecinos pueden quedar a menos del alcance de la
autocorrelación. En el primer piloto, 75 pares de recortes de entrenamiento y validación tenían
sus centros a menos de 2,7 km, así que podían compartir terreno. Desde el tercer piloto se deja
afuera todo recorte que tenga algún píxel a menos de 5.161 m (el mayor alcance medido en los
semivariogramas) de un recorte de otra partición @roberts2017crossvalidation: primero los del
resto cerca de test y, después de sortear validación, los de entrenamiento cerca de validación.
Cuesta caro: en el tercer piloto, de 3.165 recortes fuera de test quedaron 1.552 para entrenar
y 502 para validar. La misma distancia se aplica a las tres regiones reservadas: al construir los
recortes solo se los había mantenido fuera de las cajas, y una revisión de independencia
(10 de noviembre de 2026) encontró 23 recortes de entrenamiento, validación o test a menos de
5.161 m, el más cercano a 1.397 m. La misma revisión extendió la regla al AOI del caso de
estudio, donde se evalúa la precisión (6 recortes de entrenamiento y 2 de test estaban a menos de
esa distancia), y al área de desarrollo, donde se elige el filtro del mapa de cambio (un recorte
de entrenamiento, en 2019 y 2023, estaba adentro). En la partición final, con los 5.749 recortes,
quedan 1.973 para entrenar, 655 para validar y 975 para test; 2.146 quedan afuera por la
separación. Un chequeo independiente confirma que ningún recorte usado queda a menos de 5.161 m de
otra partición, de las regiones reservadas, del AOI o del área de desarrollo.

*Tercer piloto y reglas congeladas.* El tercer piloto repite el primero con todos los recortes,
con la separación anterior y con dos correcciones del código (una clase ausente de la referencia
y de la predicción ya no suma un Dice de 1, y validación se mide sobre el recorte entero). Como
cada piloto ajustó el diseño del siguiente, su documento registrado fija de una vez todas las
reglas que quedan: la partición final, la selección y el test. Un cambio posterior pasa a ser
una enmienda con fecha. Dos de esas reglas son convenciones declaradas. El tamaño de validación
no puede superar el de la validación provisoria del piloto (291 bloques tras la tercera tanda,
según una enmienda del 23 de octubre de 2026), porque con la separación una validación más
grande le quita recortes al entrenamiento y la selección entrenaría con menos datos de los que
usó el piloto para medir sus reglas. Si la curva sigue subiendo, se descarga a lo sumo una
tanda más, y después se sigue igual y se informa como limitación. Con la tercera tanda (5.749
recortes) la curva todavía sube (0,772, 0,797, 0,807 y 0,815 con el 25, 50, 75 y 100 %), así que
no se descargan más y se informa como limitación; quedan una paciencia de 16 épocas, un tope de
100 y 25.000 celdas por árbol. La última regla fija el hardware: la misma semilla no garantiza el
mismo resultado en otra plataforma @pytorchreproducibility, así que toda la selección y el test
corren en un mismo modelo de GPU, el script se detiene si encuentra otro y, si ese modelo deja de
estar disponible, la selección se repite entera en el nuevo.

*Repetir una semilla no repite el modelo.* Aun en la misma GPU, con la misma semilla y el mismo
código, entrenar en GPU no da un resultado idéntico bit a bit @pytorchreproducibility: las
corridas se separan y el corte temprano las termina en épocas distintas. La regla de hardware
quita las diferencias entre plataformas, no esta variación. Por eso el test se corre una sola
vez y no se repite, y las semillas reentrenadas para las regiones reservadas se tratan como
corridas nuevas de la misma configuración.

*Clasificación de zonas enteras.* Para el AOI, el área de desarrollo y las regiones reservadas
la imagen se arma en la misma grilla UTM de 10 m de los recortes, con bordes en múltiplos de
30 m y partida en el límite de zona UTM cuando la zona lo cruza. La U-Net recorre la grilla con
ventanas de su tamaño que se solapan a la mitad y promedia las probabilidades de 30 m de cada
celda, la misma regla con que se predice un recorte entero; la grilla lleva un margen de media
ventana, así que toda celda queda bajo cuatro ventanas. El Random Forest clasifica el promedio
de cada bloque de 3×3. Se verificó en recortes sintéticos que el resultado coincide con la
predicción directa (diferencia máxima 1,1·10#super[-6]) y no depende de en cuántos pedazos se
descarga la imagen, y que dos recortes de entrenamiento descargados por esta vía son idénticos
a los guardados. Una celda con un hueco de imagen en cualquiera de los dos compuestos queda sin
clasificar.

*Regiones reservadas.* Cada región se clasifica entera, en 2019 y 2023, con las 5 semillas de
cada modelo, y se mide el Dice macro contra MapBiomas sobre todas sus celdas con etiqueta, sin
sorteo. La regla para declarar un ganador es la del test. Como control aparte se informa el
acuerdo con ESA WorldCover 2021; su clase de pastizal no separa pastura manejada, así que para
pasto es un control débil.

== Detección de cambio y evaluación de exactitud

*Cambio bosque/no bosque con post-proceso pre-registrado.* El primer mapa de cambio del AOI
reportaba 1.007 ha de pérdida de bosque; Hansen Global Forest Change registra 0,1 ha en
2020-2023 y MapBiomas no coincide con ninguno de esos píxeles, así que era casi todo error
de comisión. El producto principal pasó a ser el cambio bosque/no bosque, y el post-proceso
se eligió con una regla escrita y registrada en MLflow antes de puntuar: entre 12
configuraciones, la que menos pérdida falsa deja en el AOI sin perder más de la mitad de la
pérdida confirmada en un área de desarrollo con deforestación real. Con la CNN final
quedó elegida confianza ≥ 0,9 en ambas fechas, persistencia en 2022 y unidad mínima de
mapeo: pérdida mapeada de 8,1 ha. (Con CNN anteriores, la misma regla había dejado 81,9 ha
y 7,6 ha.) Para la U-Net la regla cambia en dos puntos: la pérdida falsa se mide en el bosque
estable confirmado del área de desarrollo y no en el AOI, para que el AOI, donde se evalúa la
exactitud, no intervenga en la elección del filtro; y la unidad mínima de mapeo se expresa en
celdas de 30 m (0,5 ha son 5,6 celdas de 0,09 ha; se redondea a 6 para que ninguna mancha
conservada quede por debajo de 0,5 ha). La regla nueva quedó registrada con su huella
SHA-256 antes de puntuar la primera configuración.

*Explicaciones con Seg-Grad-CAM.* En segmentación no hay una etiqueta por recorte que explicar,
así que se explica la suma del puntaje de una clase sobre una región del mapa, por ejemplo una
mancha de pérdida entera @vinogradova2020segcam. El mapa de calor sale del cuello de botella de
la U-Net (6×6 en una ventana de 48 px) y se afina a 10 m con retropropagación guiada. Se verificó
que depende de la clase explicada: sobre la misma región, la clase predicha y otra clase dan
mapas distintos (diferencia media 0,33). El Random Forest no tiene gradientes ni mapas de
activación, así que no admite esta explicación.

*Evaluación contra referencia independiente.* La exactitud medida hasta ahí es acuerdo con
otros mapas, no con el terreno. El test final usa la vara que el propio proyecto del caso
de estudio fija para su monitoreo (VM0007): puntos interpretados sobre imagen de alta
resolución, al menos 50 por clase, exactitud general ≥ 90 %. Para proyectos nuevos, Verra
reemplazó VM0007 por VM0048 y su módulo VMD0055 (versión 1.2, vigente desde el 9 de
diciembre de 2026), que miden de otra forma: el área de pérdida sale de una muestra
interpretada sobre imagen de 10 m o mejor, y el mapa solo organiza ese muestreo. Al mapa de
bosque de referencia le pide exactitud del usuario y del productor mayor a 90 % en bosque y de
70 % o más en deforestación, o 80 % y 60 % donde al menos la mitad del bosque de la
jurisdicción tiene menos de 50 % de copa, con 100 observaciones por clase del mapa, o menos si
la deforestación mapeada no alcanza para 100 parcelas sin superponerse (VMD0055 v1.2, p. 157).
Esa vara se aplica al mapa de bosque de referencia de la jurisdicción y, si el proyecto
presenta uno propio, también a ese; la definición de bosque la fija Verra para cada
jurisdicción y para Paraguay todavía no está publicada. Se informan las dos varas, como se
acordó con el orientador: VM0007 para comparar con lo que reporta el proyecto, y VM0048 para la
conclusión general. El diseño, fijado antes de interpretar:

- *Muestra estratificada de 340 puntos* en seis estratos: pérdida y ganancia mapeadas, el
  cambio que el post-proceso descartó, una franja de 60 m alrededor del cambio y de la
  pérdida que marcan Hansen o MapBiomas, y bosque y no bosque estables. Los estratos extra
  apuntan a donde puede esconderse pérdida que el mapa no vio.
- *Estimadores de Stehman (2014) y Olofsson et al. (2014)* para la exactitud y las áreas
  ajustadas por error con intervalo de confianza. Esas áreas, no los píxeles mapeados, son
  las que pasan a la estimación de carbono.
- *Dos definiciones de bosque:* la del proyecto (MDL: 25 % de copa, 0,5 ha, 5 m) como
  principal y la del nivel de referencia nacional (FREL, Región Occidental: 10 % de copa,
  1 ha, 3 m) como secundaria, derivada de los atributos registrados por punto sin
  interpretar dos veces.
- *Imagen de referencia:* Esri World Imagery Wayback (alrededor de 0,5 m) donde hay una
  captura del mismo año, con su fecha registrada por punto, y CBERS-4A WPM (2 m) donde no la
  hay. Cuánto error agrega CBERS se midió antes de usarlo (capítulo 3). Para 2019 no hay Esri
  ni Google Earth Pro sobre el área del proyecto, y se usa Planet (PlanetScope, 3 m) con el
  mismo protocolo y sin ver la etiqueta de 2023: a 3 m puede no verse cada copa, pero lo que
  decide la pérdida es si un punto que en 2023 no es bosque era monte o ya estaba desmontado.
  Los 340 puntos se etiquetan en 2019, también los que son bosque en 2023, para poder ver la
  ganancia. No se afirma que 3 m sea alta resolución en el sentido de VM0007: la exactitud de 2019
  se informa como apoyada en una referencia más débil que la de 2023. Antes de usar Planet se mide
  su error con 30 puntos de 2023 etiquetados sobre Planet y comparados con su etiqueta de Esri,
  con la misma vara que el piloto de CBERS.
  Sentinel-2 no sirve de referencia, porque es la entrada del propio modelo.
- *Interpretación por cruces:* cada punto se juzga en la parcela de 0,5 ha que lo rodea, como
  en Bastin et al. (2017). El intérprete solo marca cuáles de 25 cruces (4 % cada una) caen
  sobre copa; la clase de copa y la etiqueta salen del conteo. La superficie la cumple la
  parcela por construcción y la altura, que no se ve en la imagen, se da por cumplida; para el
  FREL, la parcela aproxima el mínimo de 1 ha. Las dos cosas se declaran como limitación.
- *Resultado central:* la exactitud del usuario y del productor de la clase pérdida. En un
  área casi intacta, la exactitud general es alta casi sin importar el mapa de cambio.
- *Consistencia del intérprete:* repetición a ciegas del 20 % de los puntos (128 en 2023 y 68 del área del proyecto en 2019), sorteados
  por muestra, con identificadores nuevos y en orden aleatorio. No hubo una segunda persona
  disponible, así que la repetición la hace el mismo intérprete, que además es el autor del
  modelo, y se hace al menos 14 días después de la primera pasada en 2023 y 15 en 2019. Se declara como limitación.
- *Revisión entre fechas:* como 2019 se etiqueta sin ver 2023, el ruido de cada fecha podría
  inventar cambio, y en el estrato de bosque estable cada punto representa unas 166 ha. Antes de
  estimar áreas, todo punto con etiquetas distintas en 2019 y 2023 se revisa con las dos imágenes:
  el cambio queda solo si se ve. La revisión puede quitar cambio pero no agregarlo, y eso se declara.

