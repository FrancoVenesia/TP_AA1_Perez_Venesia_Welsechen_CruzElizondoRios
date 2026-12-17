# Inferencia de lluvia con Docker

Predice si al día siguiente va a llover la ciudad donde se ubica cada estación meteorológica. Emplea el modelo de Red Neuronal Optimizada.

## Contenido

| Archivo | Descripción |
|---|---|
| `inferencia.py` | Script de inferencia: preprocesa los datos crudos y predice. |
| `preprocesamiento.joblib` | Imputador y escaladores ajustados en train, variables del modelo, mapeos y umbral. |
| `modelo.keras` | Red neuronal entrenada. |
| `requirements.txt` | Librerías. |
| `Dockerfile` | Definición de la imagen. |
| `files/input.csv` | Entrada de ejemplo. |

## Requisitos

Docker instalado y en ejecución.

## 1. Construir la imagen

Desde esta carpeta (`TP_2/docker`):

```
docker build -t lluvia-inferencia .
```

## 2. Preparar la entrada

Dejar en `files/input.csv` las observaciones del día, una fila por estación, con las columnas del dataset original:

```
Date,Location,MinTemp,MaxTemp,Rainfall,Evaporation,Sunshine,WindGustDir,WindGustSpeed,WindDir9am,WindDir3pm,WindSpeed9am,WindSpeed3pm,Humidity9am,Humidity3pm,Pressure9am,Pressure3pm,Cloud9am,Cloud3pm,Temp9am,Temp3pm,RainToday
```

- `Date` con formato `AAAA-MM-DD`.
- `Location` debe ser una de las 49 estaciones del dataset.
- Las mediciones pueden venir vacías: se imputan igual que en el notebook.
- Otras columnas que tenga el archivo (por ejemplo `Unnamed: 0`) se ignoran.


## 3. Ejecutar el contenedor

La carpeta `files` se monta en `/files` dentro del contenedor.

Windows (PowerShell):

```
docker run -it --rm --name lluvia-inferencia-container -v "${PWD}/files:/files" lluvia-inferencia
```

Windows (CMD):

```
docker run -it --rm --name lluvia-inferencia-container -v "%cd%/files:/files" lluvia-inferencia
```

Linux / macOS:

```
docker run -it --rm --name lluvia-inferencia-container -v "$(pwd)/files:/files" lluvia-inferencia
```

## 4. Salida

El contenedor muestra por pantalla el resultado de cada estación y escribe `files/output.csv`, con una fila por estación:

| Columna | Descripción |
|---|---|
| `Date` | Fecha de la observación. |
| `Location` | Estación. |
| `ProbabilidadLluvia` | Probabilidad de lluvia para el día siguiente (cuatro decimales). |
| `RainTomorrow` | `Yes` si la probabilidad es mayor o igual a 0.39, `No` en otro caso. |

Si falta una columna, una fecha no es válida o una estación no es conocida, el contenedor termina con un mensaje que indica el problema y no escribe la salida.


