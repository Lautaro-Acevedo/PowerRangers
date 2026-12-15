# Bitácora del equipo

## Integrantes y acuerdos

Integrantes: Nicolas Troupkos, Lautaro Acevedo y Flavia Duarte. 

Las responsabilidades iniciales se verán siguiendo el flujo del proyecto definido en la intranet. El trabajo entre pares se basara en que cuando un integrante termine su tarea, entre los otros integrantes lo revisaran para no generar inconsistencias en el código.   

## Registro de trabajo

- Fecha y participantes: 1/12/26 Nicolas Troupkos, Lautaro Acevedo y Flavia Duarte
- Propósito de la sesión: Reunión Inicial
- Cambios realizados y evidencia asociada: Creación del repositorio 
- Decisiones y motivos:  Se definio el nombre del grupo junto, comprensión de los primeros requisitos del proyecto, creación del diagrama de flujo y los primeros pasos de la documentación.
- Dificultades y cómo se investigaron: Comprender el flujo del proyecto y las consignas especificas, se resolvieron consultando con los docentes. 
- Uso de IA o ayuda externa y cómo se verificó: -
- Material generado que se corrigió o descartó y motivo: Diagrama de flujo.
- Próximos pasos y responsables: Preparar y verificar el entorno  
<br>
  
- Fecha y participantes: 8/12/26 Nicolas Troupkos, Lautaro Acevedo y Flavia Duarte
- Propósito de la sesión: Configuración del entorno de docker y el sistema en n8n
- Cambios realizados y evidencia asociada: Se desarrollo el sistema de n8n por primera vez; configurando cada nodo junto a su conexión y se realizaron las primeras pruebas, las cuales dieron lugar a ajustes de prompt. En esta primera instancia las consultas fueron enviadas a traves de un chat colocado en n8n.
- Decisiones y motivos: 
- Dificultades y cómo se investigaron: Cuando se probo el flujo de n8n empezo a tardar mucho, por un problema de memoria. Se soluciono reiniciando el sistema.
- Uso de IA o ayuda externa y cómo se verificó: Se utilizó IA para conseguir el prompt adecuado.
- Material generado que se corrigió o descartó y motivo: Flujo de n8n.
- Próximos pasos y responsables: Conectar la lectura de consultas externas a n8n.
<br>



- Fecha y participantes: 11/12/26 Nicolas Troupkos, Lautaro Acevedo y Flavia Duarte
- Propósito de la sesión: Configurar la lectura de consultas desde los archivos txt de consultas.
- Cambios realizados y evidencia asociada: Configuración de la lectura de las consultas, su flujo y su lógica.
- Decisiones y motivos: Se planteo si procesar las consultas una por una o muchas a la vez, se decidio que sería más eficiente la segunda opción.
- Dificultades y cómo se investigaron: -
- Uso de IA o ayuda externa y cómo se verificó: -
- Material generado que se corrigió o descartó y motivo: Se corriguio el flujo de n8n, creación de Processor.py.
- Próximos pasos y responsables: -
<br>



- Fecha y participantes: 14/12/26 Nicolas Troupkos, Lautaro Acevedo y Flavia Duarte
- Propósito de la sesión: Ajustes finales
- Cambios realizados y evidencia asociada: Recapitulación de todo lo realizado hasta el momento; terminar tareas y corregir detalles.
- Decisiones y motivos: -
- Dificultades y cómo se investigaron: -
- Uso de IA o ayuda externa y cómo se verificó: Se utilizó IA para ajustar el limitador de tasa (RPM/TPM) y el backoff del pooling en `limitador.py` y `processor.py`; se verificó mediante ejecuciones controladas contra el webhook de n8n con lotes de prueba en `inbox/`.
- Material generado que se corrigió o descartó y motivo: -
- Próximos pasos y responsables: -
