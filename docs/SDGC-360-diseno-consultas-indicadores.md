# SDGC-360 - DiseÃ±o de consultas estadÃ­sticas para indicadores de artÃ­culos



## 1. Objetivo



DiseÃ±ar las consultas necesarias para obtener los indicadores de artÃ­culos establecidos en HU-028: cantidad de artÃ­culos por lÃ­nea temÃ¡tica y cantidad de artÃ­culos por estado.



Las consultas deben trabajar con datos reales, permitir separar los resultados por conferencia y excluir los artÃ­culos deshabilitados.



Esta actividad corresponde al diseÃ±o de las consultas. La implementaciÃ³n de los cÃ¡lculos y porcentajes corresponde a SDGC-361.



## 2. Origen de los datos



Las consultas utilizan el modelo `Articulo`, ubicado en `backend/articulos/models.py`.



Campos relevantes:



- `id_articulo`: identificador del artÃ­culo.

- `id_conferencia`: conferencia a la que pertenece.

- `id_linea`: lÃ­nea temÃ¡tica del artÃ­culo.

- `estado_articulo`: estado actual del artÃ­culo.

- `habilitado`: indica si el artÃ­culo estÃ¡ habilitado.



Para mostrar los resultados se utilizarÃ¡n tambiÃ©n los campos `nombre` de los modelos `Conferencia` y `LineaTematica`.



## 3. Criterio general de consulta



Las consultas partirÃ¡n de:



```python

Articulo.objects.filter(habilitado=True)

```



Este filtro garantiza que los artÃ­culos deshabilitados no participen en los indicadores operativos.



Se utilizarÃ¡n `values()` y `annotate(Count(...))` para agrupar los registros y contar los artÃ­culos de cada grupo, siguiendo patrones que ya existen en el proyecto.



No se utilizarÃ¡ directamente `consultar_articulos()` de `queries.py`, porque esa funciÃ³n estÃ¡ orientada a recuperar artÃ­culos completos con sus autores y versiones, mientras que los indicadores necesitan consultas de agrupaciÃ³n y conteo.



## 4. Consulta de artÃ­culos por lÃ­nea temÃ¡tica



### PropÃ³sito



Obtener la cantidad de artÃ­culos habilitados registrados en cada lÃ­nea temÃ¡tica, diferenciando los resultados por conferencia.



### AgrupaciÃ³n



- Identificador de la conferencia.

- Nombre de la conferencia.

- Identificador de la lÃ­nea temÃ¡tica.

- Nombre de la lÃ­nea temÃ¡tica.



### DiseÃ±o propuesto



```python

from django.db.models import Count



from .models import Articulo





def consultar_articulos_por_linea():

       return (

           Articulo.objects

           .filter(habilitado=True)

           .values(

               'id_conferencia_id',

               'id_conferencia__nombre',

               'id_linea_id',

               'id_linea__nombre',

           )

           .annotate(total=Count('id_articulo'))

           .order_by(

               'id_conferencia_id',

               'id_linea__nombre',

           )

       )

```



## 5. Consulta de artÃ­culos por estado



### PropÃ³sito



Obtener la cantidad de artÃ­culos habilitados en cada estado, diferenciando los resultados por conferencia.



### AgrupaciÃ³n



- Identificador de la conferencia.

- Nombre de la conferencia.

- Estado del artÃ­culo.



### DiseÃ±o propuesto



```python

def consultar_articulos_por_estado():

       return (

           Articulo.objects

           .filter(habilitado=True)

           .values(

               'id_conferencia_id',

               'id_conferencia__nombre',

               'estado_articulo',

           )

           .annotate(total=Count('id_articulo'))

           .order_by(

               'id_conferencia_id',

               'estado_articulo',

           )

       )

```



## 6. Reglas y consideraciones



1\. Las dos consultas deben excluir los artÃ­culos con `habilitado=False`.

2\. Los resultados deben diferenciarse por conferencia para evitar mezclar informaciÃ³n de distintas conferencias.

3\. La consulta por lÃ­nea temÃ¡tica debe identificar cada lÃ­nea mediante su identificador y nombre.

4\. La consulta por estado debe agrupar los valores reales almacenados en `estado_articulo`, sin asumir que existe una lista exhaustiva de estados.

5\. No se debe confundir `Articulo.habilitado` con `LineaTematica.habilitada`. HU-028 exige excluir artÃ­culos deshabilitados, pero no establece excluir lÃ­neas temÃ¡ticas deshabilitadas.

6\. Las consultas deben utilizar agregaciÃ³n en la base de datos, evitando recuperar todos los objetos `Articulo` para contarlos en Python.

7\. Los porcentajes y demÃ¡s cÃ¡lculos derivados se desarrollarÃ¡n en SDGC-361.



## 7. RelaciÃ³n con HU-028



El diseÃ±o responde a los indicadores solicitados:



- CA-209: obtener cantidades correctas de artÃ­culos.

- CA-211: consultar informaciÃ³n basada en los datos registrados.

- CA-214A: obtener cantidades de artÃ­culos por lÃ­nea temÃ¡tica.

- CA-214B: obtener cantidades de artÃ­culos por estado.

- CA-214C: excluir artÃ­culos deshabilitados de los indicadores operativos.



La integraciÃ³n visual de los resultados corresponde a las actividades asignadas para el dashboard.



## 8. Resultado de SDGC-360



Se definieron dos consultas estadÃ­sticas independientes: una para agrupar artÃ­culos por conferencia y lÃ­nea temÃ¡tica, y otra para agruparlos por conferencia y estado.



Ambas utilizan el ORM de Django, filtran los artÃ­culos habilitados y cuentan los registros mediante `Count()`.



Este diseÃ±o sirve como base para SDGC-361, donde se implementarÃ¡n los cÃ¡lculos de los indicadores y los porcentajes que correspondan.


