# Inferencia: predice si mañana llueve en cada estación a partir de las observaciones crudas del día.

import os
import sys
from pathlib import Path

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # oculta los mensajes informativos de TensorFlow

import joblib
import numpy as np
import pandas as pd
import tensorflow as tf

CARPETA = Path(__file__).resolve().parent
ENTRADA = '/files/input.csv'
SALIDA = '/files/output.csv'

# Columnas crudas del dataset empleadas
COLUMNAS_ENTRADA = ['Date', 'Location', 'MinTemp', 'MaxTemp', 'Rainfall', 'Evaporation', 'Sunshine',
                    'WindGustDir', 'WindGustSpeed', 'WindDir9am', 'WindDir3pm',
                    'WindSpeed9am', 'WindSpeed3pm', 'Humidity9am', 'Humidity3pm',
                    'Pressure9am', 'Pressure3pm', 'Cloud9am', 'Cloud3pm',
                    'Temp9am', 'Temp3pm', 'RainToday']

# Binarios generados
artefactos = joblib.load(CARPETA / 'preprocesamiento.joblib')
modelo = tf.keras.models.load_model(CARPETA / 'modelo.keras')


def validar(entrada):
    """Corta con un error si la entrada no tiene lo que necesita el modelo."""
    faltantes = [col for col in COLUMNAS_ENTRADA if col not in entrada.columns]
    if faltantes:
        raise ValueError(f'faltan las columnas {faltantes}')
    if entrada.empty:
        raise ValueError('el archivo no tiene filas')
    if pd.to_datetime(entrada['Date'], errors='coerce').isna().any():
        raise ValueError('hay fechas vacías o con formato inválido en Date (se espera AAAA-MM-DD)')
    desconocidas = sorted(set(entrada['Location'].astype(str)) - set(artefactos['ciudad_region']))
    if desconocidas:
        raise ValueError(f'estaciones sin región asignada: {desconocidas}')


def preparar(entrada):
    """Mismas transformaciones que las secciones 1.1 a 1.4 del notebook."""
    df = entrada.copy()

    # 1.1.2: el 9 de la nubosidad (cielo no observable) pasa a 8
    for col in ['Cloud9am', 'Cloud3pm']:
        df.loc[df[col] == 9, col] = 8

    # 1.1.3: día del año y direcciones del viento en forma cíclica, RainToday en 0/1, regiones one-hot
    dia_del_anio = pd.to_datetime(df['Date']).dt.dayofyear
    df['DayOfYear_sin'] = np.sin(2 * np.pi * dia_del_anio / 365)
    df['DayOfYear_cos'] = np.cos(2 * np.pi * dia_del_anio / 365)
    df['RainToday'] = df['RainToday'].map({'Yes': 1, 'No': 0})
    for col in ['WindGustDir', 'WindDir9am', 'WindDir3pm']:
        radianes = np.deg2rad(df[col].map(artefactos['direccion_a_grados']))
        df[f'{col}_sin'] = np.sin(radianes)
        df[f'{col}_cos'] = np.cos(radianes)
    region = 'Region_' + df['Location'].map(artefactos['ciudad_region'])
    for col in artefactos['columnas_region']:
        df[col] = (region == col).astype(int)

    X = df[artefactos['features']].copy()

    # numéricas con el IterativeImputer de train
    cols_imp = artefactos['cols_imp']
    X[cols_imp] = artefactos['imputador'].transform(X[cols_imp])
    for col, (minimo, maximo) in artefactos['rangos'].items():
        X[col] = X[col].clip(minimo, maximo)

    # direcciones del viento: sin viento -> (0, 0)
    for hora in ('9am', '3pm'):
        sin_viento = X[f'WindDir{hora}_sin'].isna() & (X[f'WindSpeed{hora}'] == 0)
        X.loc[sin_viento, [f'WindDir{hora}_sin', f'WindDir{hora}_cos']] = 0.0

    def copiar(destino, fuentes):
        for comp in ('sin', 'cos'):
            for fuente in fuentes:
                X[f'{destino}_{comp}'] = X[f'{destino}_{comp}'].fillna(X[f'{fuente}_{comp}'])

    copiar('WindDir3pm', ['WindGustDir', 'WindDir9am'])
    copiar('WindGustDir', ['WindDir3pm', 'WindDir9am'])
    copiar('WindDir9am', ['WindDir3pm', 'WindGustDir'])
    dir_sc = [f'{d}_{c}' for d in ('WindDir9am', 'WindDir3pm', 'WindGustDir') for c in ('sin', 'cos')]
    X[dir_sc] = X[dir_sc].fillna(0.0)

    #RainToday a partir de Rainfall imputada
    X['RainToday'] = X['RainToday'].fillna((X['Rainfall'] > 1).astype(int))

    # 1.4: escalado con los escaladores ajustados en train
    X[artefactos['asimetricas']] = artefactos['escalador_robusto'].transform(X[artefactos['asimetricas']])
    X[artefactos['resto_numericas']] = artefactos['escalador'].transform(X[artefactos['resto_numericas']])
    return X


def predecir(entrada):
    """Probabilidad de lluvia y predicción (Yes/No) con el umbral elegido en validación."""
    X = preparar(entrada)
    proba = modelo.predict(X.to_numpy(dtype='float32'), batch_size=4096, verbose=0).ravel()
    return pd.DataFrame({'Date': entrada['Date'].to_numpy(),
                         'Location': entrada['Location'].to_numpy(),
                         'ProbabilidadLluvia': proba.round(4),
                         'RainTomorrow': np.where(proba >= artefactos['umbral'], 'Yes', 'No')})


def main():
    ruta_entrada = sys.argv[1] if len(sys.argv) > 1 else ENTRADA
    ruta_salida = sys.argv[2] if len(sys.argv) > 2 else SALIDA
    try:
        entrada = pd.read_csv(ruta_entrada)
        validar(entrada)
    except (FileNotFoundError, ValueError) as error:
        sys.exit(f'Error en la entrada ({ruta_entrada}): {error}')

    salida = predecir(entrada)

    # Resultado de cada estación por pantalla
    print(f'{"Fecha":<12}{"Estación":<18}{"Probabilidad":>12}  Lluvia mañana')
    for fila in salida.itertuples(index=False):
        print(f'{fila.Date:<12}{fila.Location:<18}{fila.ProbabilidadLluvia:>12.4f}  {fila.RainTomorrow}', flush=True)

    salida.to_csv(ruta_salida, index=False)
    print(f'\n{len(salida)} predicciones guardadas en {ruta_salida} '
          f'(lluvia en {(salida["RainTomorrow"] == "Yes").sum()} estaciones)')


if __name__ == '__main__':
    main()
