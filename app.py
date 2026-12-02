import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st
from scipy import stats

st.set_page_config(page_title='Sismos significativos 1965-2016', page_icon='🌎', layout='wide')
sns.set_theme(style='whitegrid', context='notebook')

ETIQUETAS_TIPO = {
    'Earthquake': 'Sismo natural',
    'Nuclear Explosion': 'Explosión nuclear',
    'Explosion': 'Explosión',
    'Rock Burst': 'Estallido de roca',
}
CLASES_PROF = ['Superficial (≤70 km)', 'Intermedia (70–300 km)', 'Profunda (>300 km)']
CLASES_MAG = ['Moderado (5.5–5.9)', 'Fuerte (6.0–6.9)', 'Mayor (7.0–7.9)', 'Gran (≥8.0)']
COLORES_PROF = ['#e76f51', '#2a9d8f', '#264653']
NOMBRE_CORTO_PROF = dict(zip(CLASES_PROF, ['Superficial', 'Intermedia', 'Profunda']))
COLOR_POR_CLASE = dict(zip(CLASES_PROF, COLORES_PROF))
COLUMNAS = ['Date', 'Time', 'Latitude', 'Longitude', 'Type', 'Depth', 'Magnitude', 'Magnitude Type']


@st.cache_data
def cargar_datos(ruta='database.csv'):
    df = pd.read_csv(ruta, usecols=COLUMNAS)
    df['Datetime'] = pd.to_datetime(df['Date'] + ' ' + df['Time'], format='%m/%d/%Y %H:%M:%S', errors='coerce')
    sin_fecha = df['Datetime'].isna()
    df.loc[sin_fecha, 'Datetime'] = (pd.to_datetime(df.loc[sin_fecha, 'Date'], errors='coerce', utc=True)
                                     .dt.tz_localize(None))
    df['Year'] = df['Datetime'].dt.year.astype(int)
    df['Tipo'] = df['Type'].map(ETIQUETAS_TIPO)
    df['Depth_Class'] = pd.cut(df['Depth'], bins=[-np.inf, 70, 300, np.inf], labels=CLASES_PROF)
    df['Magnitude_Class'] = pd.cut(df['Magnitude'], bins=[-np.inf, 6.0, 7.0, 8.0, np.inf],
                                   labels=CLASES_MAG, right=False)
    return df


def prueba_t(datos):
    sismo = datos.loc[datos['Type'] == 'Earthquake', 'Depth'].dropna()
    nuclear = datos.loc[datos['Type'] == 'Nuclear Explosion', 'Depth'].dropna()
    if len(sismo) < 2 or len(nuclear) < 2:
        return None
    t, p = stats.ttest_ind(sismo, nuclear, equal_var=False)
    n1, n2 = len(sismo), len(nuclear)
    sp = np.sqrt(((n1 - 1) * sismo.var() + (n2 - 1) * nuclear.var()) / (n1 + n2 - 2))
    d = (sismo.mean() - nuclear.mean()) / sp
    u, p_mw = stats.mannwhitneyu(sismo, nuclear, alternative='two-sided')
    return {'n1': n1, 'n2': n2, 'media1': sismo.mean(), 'media2': nuclear.mean(),
            'mediana1': sismo.median(), 'mediana2': nuclear.median(),
            't': t, 'p': p, 'd': d, 'u': u, 'p_mw': p_mw}


df = cargar_datos()

# ---------------- Sidebar ----------------
with st.sidebar:
    st.header('Filtros')
    st.caption('Todos los números y gráficos del tablero cambian según lo que elija aquí.')

    anio_min, anio_max = int(df['Year'].min()), int(df['Year'].max())
    VALORES_INICIALES = {'f_tipos': list(ETIQUETAS_TIPO.values()), 'f_prof': CLASES_PROF,
                         'f_mag': (5.5, 9.1), 'f_anios': (anio_min, anio_max)}
    for clave, valor in VALORES_INICIALES.items():
        st.session_state.setdefault(clave, valor)

    def restablecer_filtros():
        for clave, valor in VALORES_INICIALES.items():
            st.session_state[clave] = valor

    tipos = st.multiselect('Tipo de evento', options=list(ETIQUETAS_TIPO.values()), key='f_tipos')
    clases_prof = st.multiselect('Profundidad del evento', options=CLASES_PROF, key='f_prof',
                                 format_func=NOMBRE_CORTO_PROF.get,
                                 help='Superficial: hasta 70 km. Intermedia: de 70 a 300 km. Profunda: más de 300 km.')
    rango_mag = st.slider('Magnitud', min_value=5.5, max_value=9.1, step=0.1, key='f_mag')
    rango_anio = st.slider('Años', min_value=anio_min, max_value=anio_max, key='f_anios')
    st.button('Restablecer filtros', on_click=restablecer_filtros, width='stretch')

    st.divider()
    st.caption('Fuente: U.S. Geological Survey (USGS), *Significant Earthquakes, 1965–2016*, vía Kaggle.')

df_f = df[df['Tipo'].isin(tipos)
          & df['Depth_Class'].isin(clases_prof)
          & df['Magnitude'].between(*rango_mag)
          & df['Year'].between(*rango_anio)]

# ---------------- Encabezado ----------------
st.title('Sismos significativos en el mundo, 1965–2016')
st.markdown('Tablero interactivo construido sobre el análisis exploratorio del catálogo de sismos de magnitud '
            '5.5 o mayor del Servicio Geológico de Estados Unidos (USGS). Muestra **dónde**, **cuándo**, '
            '**qué tan fuertes** y **a qué profundidad** ocurrieron los sismos más importantes en 52 años.')

if df_f.empty:
    st.warning('Ningún registro cumple los filtros seleccionados. Amplíe el rango de magnitud o de años, '
               'o seleccione más tipos de evento.')
    st.stop()

tab_exp, tab_vis, tab_est, tab_hal = st.tabs(['Exploración de datos', 'Visualizaciones',
                                              'Validación estadística', 'Hallazgos'])


def mostrar(fig, contenedor=st):
    fig.tight_layout()
    contenedor.pyplot(fig)
    plt.close(fig)


def de_cada_diez(parte, total):
    return round(parte / total * 10) if total else 0


# ---------------- Exploración de datos ----------------
with tab_exp:
    st.subheader('Resumen de los registros seleccionados')
    fila1 = st.columns(3)
    fila1[0].metric('Registros', f'{len(df_f):,}'.replace(',', ' '),
                    help=f'Equivale al {len(df_f) / len(df) * 100:.1f} % de los {len(df):,} eventos del catálogo.'
                    .replace(',', ' '))
    fila1[1].metric('Magnitud media', f'{df_f["Magnitude"].mean():.2f}',
                    help='Promedio de la magnitud de los eventos seleccionados.')
    fila1[2].metric('Profundidad media', f'{df_f["Depth"].mean():.1f} km',
                    help='Promedio de la profundidad a la que se originaron los eventos.')
    fila2 = st.columns(2)
    fila2[0].metric('Desv. estándar magnitud', f'{df_f["Magnitude"].std():.2f}' if len(df_f) > 1 else 'n/d',
                    help='Desviación estándar de la magnitud: qué tanto se alejan las magnitudes de su promedio.')
    fila2[1].metric('Desv. estándar profundidad', f'{df_f["Depth"].std():.1f} km' if len(df_f) > 1 else 'n/d',
                    help='Desviación estándar de la profundidad: qué tanto se alejan las profundidades de su promedio.')

    st.caption('La desviación estándar indica qué tan dispersos están los valores alrededor del promedio: '
               'entre más alta, más diferentes son los eventos entre sí.')

    tabla = (df_f[['Datetime', 'Tipo', 'Latitude', 'Longitude', 'Magnitude', 'Magnitude Type',
                   'Depth', 'Depth_Class', 'Magnitude_Class']]
             .rename(columns={'Datetime': 'Fecha y hora (UTC)', 'Latitude': 'Latitud',
                              'Longitude': 'Longitud', 'Magnitude': 'Magnitud',
                              'Magnitude Type': 'Tipo de magnitud', 'Depth': 'Profundidad (km)',
                              'Depth_Class': 'Clase de profundidad', 'Magnitude_Class': 'Clase de magnitud'})
             .sort_values('Fecha y hora (UTC)'))
    st.dataframe(tabla, width='stretch', hide_index=True, height=420)
    st.download_button('Descargar los registros filtrados (CSV)',
                       data=tabla.to_csv(index=False).encode('utf-8-sig'),
                       file_name='sismos_filtrados.csv', mime='text/csv')

    with st.expander('Ver estadísticas descriptivas de magnitud y profundidad'):
        desc = df_f[['Magnitude', 'Depth']].describe().T
        desc['CV (%)'] = desc['std'] / desc['mean'] * 100
        desc.index = ['Magnitud', 'Profundidad (km)']
        st.dataframe(desc.round(2), width='stretch')

# ---------------- Visualizaciones ----------------
with tab_vis:
    st.subheader('Dónde, cuándo, qué tan fuertes y a qué profundidad')
    st.caption('Los cuatro gráficos se recalculan con los filtros activos. Debajo de cada pregunta está la '
               'conclusión para la selección actual.')

    n_total = len(df_f)

    # Dónde
    st.markdown('#### ¿Dónde ocurren?')
    if 'Sismo natural' in tipos:
        st.markdown('**Los epicentros no se reparten al azar:** se concentran en franjas alrededor del océano '
                    'Pacífico y en una franja que va del Mediterráneo hasta Indonesia.')
    else:
        st.markdown('**Los eventos seleccionados se concentran en unos pocos lugares del planeta.**')
    fig, ax = plt.subplots(figsize=(13, 6))
    sns.scatterplot(data=df_f, x='Longitude', y='Latitude', size='Magnitude', sizes=(4, 130),
                    hue='Depth_Class', hue_order=CLASES_PROF, palette=COLOR_POR_CLASE,
                    alpha=0.55, edgecolor=None, ax=ax)
    ax.set_xlim(-180, 180)
    ax.set_ylim(-90, 90)
    ax.set_title('Ubicación de cada evento (tamaño = magnitud, color = profundidad)')
    ax.set_xlabel('Longitud (°)')
    ax.set_ylabel('Latitud (°)')
    ax.legend(bbox_to_anchor=(1.01, 1), loc='upper left', title='Profundidad / Magnitud', fontsize=9)
    mostrar(fig)

    # Cuándo
    st.markdown('#### ¿Cuándo ocurren?')
    anios = range(rango_anio[0], rango_anio[1] + 1)
    por_anio = df_f.groupby('Year').size().reindex(anios, fill_value=0)
    if len(por_anio) >= 15:
        ini, fin = por_anio.iloc[:5], por_anio.iloc[-10:]
        if fin.mean() > ini.mean() * 1.1:
            tendencia = 'Cada vez se registran más eventos'
        elif fin.mean() < ini.mean() * 0.9:
            tendencia = 'Cada vez se registran menos eventos'
        else:
            tendencia = 'El número de eventos por año se mantiene parecido'
        fmt = lambda x: f'{x:.0f}' if x >= 10 or x == int(x) else f'{x:.1f}'
        st.markdown(f'**{tendencia}:** entre {ini.index[0]} y {ini.index[-1]} hubo en promedio '
                    f'{fmt(ini.mean())} por año, y entre {fin.index[0]} y {fin.index[-1]}, {fmt(fin.mean())} por año.')
    else:
        st.markdown(f'**En el periodo seleccionado se registraron en promedio {por_anio.mean():.0f} eventos por '
                    f'año.** El año con más registros fue {por_anio.idxmax()}, con {por_anio.max()}.')
    por_tipo = df_f.groupby(['Year', 'Tipo']).size().unstack(fill_value=0).reindex(anios, fill_value=0)
    fig, ax = plt.subplots(figsize=(13, 4))
    for tipo, color in [('Sismo natural', 'tab:blue'), ('Explosión nuclear', 'tab:red'),
                        ('Explosión', 'tab:orange'), ('Estallido de roca', 'tab:gray')]:
        if tipo in por_tipo.columns and por_tipo[tipo].sum() > 0:
            ax.plot(por_tipo.index, por_tipo[tipo], marker='o', ms=3, color=color, label=tipo)
    ax.set_title('Eventos registrados cada año')
    ax.set_xlabel('Año')
    ax.set_ylabel('Cantidad de eventos')
    ax.legend(title='Tipo de evento')
    mostrar(fig)

    col_m, col_p = st.columns(2)

    # Qué tan fuertes
    with col_m:
        st.markdown('#### ¿Qué tan fuertes son?')
        clases = df_f['Magnitude_Class'].value_counts().reindex(CLASES_MAG).fillna(0).astype(int)
        grandes = (f'Solo {clases.iloc[3]} llegaron a magnitud 8 o más.' if clases.iloc[3] > 1 else
                   'Solo uno llegó a magnitud 8 o más.' if clases.iloc[3] == 1 else
                   'Ninguno llegó a magnitud 8 o más.')
        st.markdown(f'**{de_cada_diez(clases.iloc[0], n_total)} de cada 10 eventos son moderados** (magnitud 5.5 a '
                    f'5.9). {grandes}')
        nombres = ['Moderados\n(5.5 a 5.9)', 'Fuertes\n(6 a 6.9)', 'Muy fuertes\n(7 a 7.9)', 'Grandes\n(8 o más)']
        fig, ax = plt.subplots(figsize=(7, 4.5))
        sns.barplot(x=nombres, y=clases.values, hue=nombres, palette='YlOrRd', legend=False, ax=ax)
        for i, v in enumerate(clases.values):
            ax.text(i, v, f'{v:,}'.replace(',', ' ') + f'\n({v / n_total * 100:.1f} %)',
                    ha='center', va='bottom', fontsize=9)
        ax.set_ylim(0, clases.max() * 1.2)
        ax.set_title('Eventos según su magnitud')
        ax.set_xlabel('')
        ax.set_ylabel('Cantidad de eventos')
        mostrar(fig, col_m)

    # A qué profundidad
    with col_p:
        st.markdown('#### ¿A qué profundidad se originan?')
        prof = df_f['Depth_Class'].value_counts().reindex(CLASES_PROF).fillna(0).astype(int)
        if prof.iloc[0] == n_total:
            st.markdown('**Todos los eventos seleccionados se originan a menos de 70 km** de profundidad.')
        else:
            profundos = (f'Solo el {prof.iloc[2] / n_total * 100:.1f} % ocurre a más de 300 km.' if prof.iloc[2] else
                         'Ninguno ocurre a más de 300 km.')
            st.markdown(f'**{de_cada_diez(prof.iloc[0], n_total)} de cada 10 eventos se originan a menos de 70 km** '
                        f'de profundidad. {profundos}')
        nombres_p = ['Superficial\n(hasta 70 km)', 'Intermedia\n(70 a 300 km)', 'Profunda\n(más de 300 km)']
        fig, ax = plt.subplots(figsize=(7, 4.5))
        ax.bar(nombres_p, prof.values, color=COLORES_PROF)
        for i, v in enumerate(prof.values):
            ax.text(i, v, f'{v:,}'.replace(',', ' ') + f'\n({v / n_total * 100:.1f} %)',
                    ha='center', va='bottom', fontsize=9)
        ax.set_ylim(0, prof.max() * 1.2)
        ax.set_title('Eventos según su profundidad')
        ax.set_ylabel('Cantidad de eventos')
        mostrar(fig, col_p)

    with st.expander('Detalle técnico: gráficos complementarios de la Tarea 3'):
        st.caption('El tipo de magnitud indica el método con que se calculó la fuerza del sismo; las escalas que '
                   'empiezan por MW se basan en la energía liberada y son las más usadas hoy.')
        col_a, col_b = st.columns(2)
        with col_a:
            conteo = df_f['Magnitude Type'].value_counts().head(10)
            fig, ax = plt.subplots(figsize=(7, 4.5))
            sns.barplot(x=conteo.values, y=conteo.index, hue=conteo.index, palette='viridis', legend=False, ax=ax)
            for i, v in enumerate(conteo.values):
                ax.text(v, i, f' {v:,}', va='center', fontsize=9)
            ax.set_xlim(0, conteo.max() * 1.15)
            ax.set_title('Eventos por tipo de magnitud (10 más frecuentes)')
            ax.set_xlabel('Número de eventos')
            ax.set_ylabel('Tipo de magnitud')
            mostrar(fig, col_a)
        with col_b:
            presentes = [c for c in CLASES_PROF if c in df_f['Depth_Class'].unique()]
            datos_violin = df_f.assign(Depth_Class=df_f['Depth_Class'].astype(str))
            fig, ax = plt.subplots(figsize=(7, 4.5))
            sns.violinplot(data=datos_violin, x='Depth_Class', y='Magnitude', hue='Depth_Class', order=presentes,
                           hue_order=presentes, palette=COLOR_POR_CLASE, inner='quartile', cut=0, legend=False,
                           ax=ax)
            n_clase = df_f['Depth_Class'].value_counts().reindex(presentes)
            ax.set_xticks(range(len(presentes)))
            ax.set_xticklabels([f'{c}\n(n = {n:,})' for c, n in n_clase.items()], fontsize=9)
            ax.set_title('Magnitud según la profundidad del sismo')
            ax.set_xlabel('Clase de profundidad')
            ax.set_ylabel('Magnitud')
            mostrar(fig, col_b)

        fig, axes = plt.subplots(1, 2, figsize=(13, 3.8))
        sns.boxplot(x=df_f['Magnitude'], color='#f4a261',
                    flierprops=dict(marker='o', markersize=3, alpha=0.4), ax=axes[0])
        axes[0].set_title('Distribución de la magnitud')
        axes[0].set_xlabel('Magnitud')
        sns.boxplot(x=df_f['Depth'], color='#2a9d8f',
                    flierprops=dict(marker='o', markersize=3, alpha=0.4), ax=axes[1])
        axes[1].set_title('Distribución de la profundidad')
        axes[1].set_xlabel('Profundidad (km)')
        mostrar(fig)

        mag_anual = df_f.groupby('Year')['Magnitude'].agg(['mean', 'max'])
        fig, ax = plt.subplots(figsize=(13, 3.8))
        ax.plot(mag_anual.index, mag_anual['max'], color='tab:purple', marker='o', ms=3,
                label='Magnitud máxima del año')
        ax.plot(mag_anual.index, mag_anual['mean'], color='tab:green', marker='s', ms=3,
                label='Magnitud promedio del año')
        ax.set_title('Magnitud máxima y promedio por año')
        ax.set_xlabel('Año')
        ax.set_ylabel('Magnitud')
        ax.legend()
        mostrar(fig)

# ---------------- Validación estadística ----------------
with tab_est:
    st.subheader('¿Los sismos naturales y las explosiones nucleares ocurren a profundidades distintas?')
    st.markdown('En la Tarea 3 se comparó la profundidad de los sismos naturales con la de las explosiones '
                'nucleares de prueba para saber si la diferencia es real o si pudo darse por casualidad.')

    res = prueba_t(df_f)
    if res is None:
        st.info('Con los filtros actuales no hay suficientes sismos naturales y explosiones nucleares para '
                'hacer la comparación. Incluya ambos tipos de evento y algún año entre 1966 y 1996, que es el '
                'periodo en que aparecen las explosiones nucleares en el catálogo.')
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric('Profundidad promedio, sismos naturales', f'{res["media1"]:.1f} km',
                  help=f'{res["n1"]:,} eventos')
        c2.metric('Profundidad promedio, explosiones nucleares', f'{res["media2"]:.1f} km',
                  help=f'{res["n2"]:,} eventos')
        c3.metric('Diferencia', f'{res["media1"] - res["media2"]:.1f} km')

        col_g, _ = st.columns([3, 2])
        fig, ax = plt.subplots(figsize=(7, 2.6))
        comp = pd.DataFrame({'Tipo de evento': ['Sismos naturales', 'Explosiones nucleares'],
                             'Profundidad promedio (km)': [res['media1'], res['media2']]})
        sns.barplot(data=comp, x='Profundidad promedio (km)', y='Tipo de evento', hue='Tipo de evento',
                    palette=['#264653', '#e76f51'], legend=False, ax=ax)
        ax.set_title('¿A qué profundidad ocurre cada tipo de evento, en promedio?')
        ax.set_ylabel('')
        mostrar(fig, col_g)

        if res['p'] < 0.05:
            st.success(
                f'**Conclusión:** la diferencia es real y no se explica por casualidad. Las explosiones nucleares '
                f'del catálogo se registran cerca de la superficie ({res["media2"]:.1f} km en promedio), mientras '
                f'que los sismos naturales abarcan profundidades mucho más variadas, con un promedio de '
                f'{res["media1"]:.0f} km. Esto no quiere decir que la profundidad baste para reconocer una '
                f'explosión: cerca de ocho de cada diez sismos naturales también son superficiales.')
        else:
            st.warning('**Conclusión:** con los registros seleccionados no hay pruebas suficientes para afirmar '
                       'que la profundidad sea distinta entre ambos tipos de evento.')

        st.caption('Esta comparación muestra que los dos grupos son diferentes, pero los datos no explican la causa. '
                   'Contexto de otras fuentes, no medido en este catálogo: los sismos se producen por el movimiento '
                   'de las placas tectónicas, a decenas o cientos de kilómetros, y las pruebas nucleares se hacían '
                   'cerca de la superficie.')

        with st.expander('Detalle técnico de la prueba (para quien lo necesite)'):
            st.markdown(
                f'- Prueba *t* de Welch para dos muestras independientes, α = 0.05\n'
                f'- t = {res["t"]:.2f}; p = {res["p"]:.2e}\n'
                f'- Tamaño del efecto (d de Cohen) = {res["d"]:.2f}\n'
                f'- Prueba de respaldo no paramétrica (Mann-Whitney): U = {res["u"]:,.0f}; p = {res["p_mw"]:.2e}\n'
                f'- n sismos naturales = {res["n1"]:,}; n explosiones nucleares = {res["n2"]:,}\n'
                f'- Medianas: {res["mediana1"]:.1f} km y {res["mediana2"]:.1f} km')

# ---------------- Hallazgos ----------------
with tab_hal:
    st.subheader('Lo que dicen los datos, en palabras sencillas')
    st.info('Esta sección resume el catálogo completo, por eso sus textos y sus dos gráficos no cambian con los '
            'filtros del panel izquierdo.')

    st.markdown('### ¿Qué analicé?')
    st.markdown(
        'Un registro de **23 412 sismos fuertes** (magnitud 5.5 o más) ocurridos en todo el mundo entre 1965 y '
        '2016, publicado por el Servicio Geológico de Estados Unidos. Cada registro indica cuándo y dónde '
        'ocurrió el evento, qué tan fuerte fue y a qué profundidad se originó. El registro también incluye 180 '
        'eventos que no son sismos naturales, casi todos explosiones nucleares de prueba.')

    st.markdown('### ¿Qué encontré?')
    st.markdown(
        '1. **La gran mayoría de los sismos fuertes son del escalón más bajo.** Siete de cada diez están entre '
        '5.5 y 5.9. En 52 años solo hubo 40 sismos de magnitud 8 o más.\n'
        '2. **Ocho de cada diez eventos se originan cerca de la superficie**, a menos de 70 km de profundidad.\n'
        '3. **Los sismos no se reparten al azar.** Se concentran en franjas bien definidas: alrededor del océano '
        'Pacífico, incluida la costa pacífica y los Andes de Suramérica, y en una franja que va del Mediterráneo '
        'hasta Indonesia.\n'
        '4. **Cada año se registran más sismos.** En 1965 hubo 339. El promedio de 1965 a 1969 fue de unos 290 '
        'por año y el de 2007 a 2016, de unos 520.\n'
        '5. **Las explosiones nucleares del catálogo se registran cerca de la superficie**, a 0.3 km en promedio y '
        'ninguna a más de 33 km, **mientras que los sismos naturales abarcan profundidades mucho más variadas**, '
        'desde la superficie hasta 700 km, con un promedio de 71 km. La diferencia no es fruto de la casualidad. '
        'Aun así, cerca de ocho de cada diez sismos naturales también son superficiales.\n'
        '6. **Los sismos que fueron registrados por muchas estaciones al calcular su profundidad también fueron '
        'registrados por muchas estaciones al calcular su magnitud.** Las dos cifras suben juntas porque ambas '
        'dependen de cuántas estaciones de medición había cerca del sismo, no porque una provoque la otra. Este '
        'dato solo existe para 636 sismos, unos 3 de cada 100 del catálogo, casi todos de los años más recientes.')

    sismos_cat = df[df['Type'] == 'Earthquake']
    col_h1, col_h2 = st.columns(2)
    with col_h1:
        por_anio_cat = sismos_cat.groupby('Year').size()
        periodos = pd.Series({'1965 a 1969': por_anio_cat.loc[1965:1969].mean(),
                              '2007 a 2016': por_anio_cat.loc[2007:2016].mean()})
        fig, ax = plt.subplots(figsize=(7, 4.5))
        ax.bar(periodos.index, periodos.values, color=['#a8dadc', '#1d3557'], width=0.55)
        for i, v in enumerate(periodos.values):
            ax.text(i, v, f'{v:.0f}', ha='center', va='bottom', fontsize=11)
        ax.set_ylim(0, periodos.max() * 1.15)
        ax.set_title('Sismos registrados por año, en promedio')
        ax.set_ylabel('Sismos por año')
        mostrar(fig, col_h1)

    with col_h2:
        reparto = (pd.crosstab(df['Type'], df['Depth_Class'], normalize='index')
                   .reindex(index=['Nuclear Explosion', 'Earthquake'], columns=CLASES_PROF) * 100)
        fig, ax = plt.subplots(figsize=(7, 4.5))
        izquierda = np.zeros(len(reparto))
        etiquetas_y = ['Explosiones\nnucleares', 'Sismos naturales']
        for clase, nombre in zip(CLASES_PROF, ['Superficial (hasta 70 km)', 'Intermedia (70 a 300 km)',
                                              'Profunda (más de 300 km)']):
            valores = reparto[clase].values
            ax.barh(etiquetas_y, valores, left=izquierda, color=COLOR_POR_CLASE[clase], label=nombre)
            for j, v in enumerate(valores):
                if v >= 8:
                    ax.text(izquierda[j] + v / 2, j, f'{v:.0f} %', ha='center', va='center',
                            color='white', fontsize=10)
            izquierda += valores
        ax.set_xlim(0, 100)
        ax.set_xlabel('Porcentaje de eventos')
        ax.set_title('¿A qué profundidad ocurre cada tipo de evento?')
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.18), ncol=2, fontsize=9, frameon=False)
        mostrar(fig, col_h2)

    st.markdown('### ¿Qué significa?')
    st.markdown('**Lo que muestran los datos**')
    st.markdown(
        '1. Los sismos moderados son los más frecuentes y los de magnitud 8 o más son raros: en promedio, menos '
        'de uno por año.\n'
        '2. La actividad sísmica registrada se concentra en ciertas regiones del planeta y no se reparte por igual.\n'
        '3. Registrarse muy cerca de la superficie es una característica de las explosiones del catálogo, pero no '
        'basta para reconocerlas, porque la mayoría de los sismos naturales también son superficiales.\n'
        '4. La relación entre las estaciones que calculan la profundidad y las que calculan la magnitud describe '
        'qué tan bien equipada estaba la red de medición en cada caso, no cómo es el sismo. No dice nada sobre la fuerza o la profundidad de los sismos y, por estar basada en tan pocos '
        'casos, no sirve para sacar conclusiones sobre todo el catálogo.')
    st.markdown('**Lo que se sabe por otras fuentes** (no se mide en este catálogo)')
    st.markdown(
        '- La sismología explica que un sismo superficial sacude con más fuerza el terreno que uno profundo de la '
        'misma magnitud. Por eso el predominio de sismos superficiales se asocia con mayor riesgo para viviendas, '
        'puentes y vías.\n'
        '- Las franjas de mayor actividad coinciden con los bordes de las placas tectónicas. Colombia está dentro '
        'del Cinturón de Fuego del Pacífico.\n'
        '- El aumento de los registros coincide con la expansión de las redes de estaciones sismológicas desde los '
        'años sesenta, así que no indica necesariamente que la Tierra tiemble más.')

    st.markdown('### ¿Qué se recomendaría?')
    st.markdown('**A partir de los datos**')
    st.markdown(
        '- Separar las explosiones y otros eventos artificiales antes de cualquier estudio sobre sismos naturales, '
        'y no usar solo la profundidad para clasificar un evento.\n'
        '- No usar el conteo anual de sismos para afirmar que la actividad sísmica va en aumento; para comparar '
        'épocas conviene usar periodos con una cobertura de estaciones parecida.\n'
        '- Antes de tomar una decisión porque dos cifras se mueven juntas, revisar qué las conecta. En este caso '
        'las dos dependen de la cantidad de estaciones, así que lo que mejora ambas mediciones es contar con una '
        'red de estaciones más densa en las zonas sísmicas.')
    st.markdown('**Apoyándose además en otras fuentes**')
    st.markdown(
        '- Exigir y revisar el cumplimiento de las normas de construcción sismorresistente, con prioridad en las '
        'zonas donde el mapa muestra más epicentros, como la costa pacífica y los Andes.\n'
        '- Diseñar los planes de emergencia pensando en sismos superficiales, que son los más frecuentes en el '
        'catálogo y, según la sismología, los que más sacuden el terreno.')

    st.divider()
    st.caption('Elaborado por Hermes Santiago Reyes Bermúdez · Programación para el Análisis de Datos '
               '(203008069A_2204), grupo 31 · Universidad Nacional Abierta y a Distancia (UNAD) · 2026')
