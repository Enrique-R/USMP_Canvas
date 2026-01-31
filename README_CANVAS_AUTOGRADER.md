# 🎓 Canvas Auto-Grader para USMP

## Descripción

Este script automatiza la calificación de la **Tarea N° 3** en Canvas LMS, analizando documentos PDF/DOCX según los criterios de la rúbrica y subiendo las calificaciones automáticamente.

## Criterios de Evaluación

| Criterio | Excelente | Bueno | Regular |
|----------|-----------|-------|---------|
| **Presentación** | Tiene portada Y ≤7 páginas | Cualquier otro caso | - |
| **Estructura** | Tabla de contenido numerada | Sin TOC numerado | - |
| **Congruencia** | Contenido sobre cálculo del PIB | Otro contenido | - |
| **Puntualidad** | Siempre excelente | - | - |
| **Fundamentación** | Referencias sin viñetas + sangría francesa | Formato incorrecto | - |
| **Análisis** | Tiene gráficos/tablas | Tiene cifras | Sin datos |

## Requisitos

```bash
# Python 3.8+
pip install requests pdfplumber python-docx
```

## Configuración

El script ya está configurado con tus datos:

```python
CANVAS_BASE_URL = "https://usmp.instructure.com"
CANVAS_TOKEN = "1950~zt3TM7hNZfRaVzLMPrakk8kD3U7UrMzku6uLuPrC27W2C6zPZX4aRYe3MZa39VPc"
COURSE_ID = 12917
ASSIGNMENT_ID = 145929
```

## Uso

### Ejecución básica

```bash
python canvas_autograder.py
```

### El script realizará:

1. ✅ Conectar con Canvas API
2. ✅ Obtener la rúbrica de la tarea
3. ✅ Descargar entregas de estudiantes
4. ✅ Analizar cada documento (PDF/DOCX)
5. ✅ Mostrar calificaciones propuestas
6. ✅ Preguntar antes de subir a Canvas
7. ✅ Generar reporte JSON

## Salida esperada

```
╔══════════════════════════════════════════════════════════════════╗
║        🎓 CANVAS AUTO-GRADER - USMP                              ║
║        Calificación Automática de Tarea N° 3                     ║
╚══════════════════════════════════════════════════════════════════╝

📡 Conectando con Canvas API...
📋 Obteniendo información de la tarea (ID: 145929)...
   Tarea: Tarea N° 3
   ✓ Rúbrica encontrada con 6 criterios

[1/25] 👤 Juan Pérez García
   📄 Procesando: Tarea3_PIB.pdf
   ⬇️ Descargando...
   🔬 Analizando documento...
   📊 Resultados del análisis:
      • Presentación... : 5.0 pts - ✓ Tiene portada y 6 páginas (≤7)
      • Estructura... : 5.0 pts - ✓ Tiene tabla de contenido numerada
      • Congruencia... : 5.0 pts - ✓ Contenido relacionado con el cálculo del PIB
      • Puntualidad... : 5.0 pts - ✓ Entrega a tiempo
      • Fundamentación... : 4.0 pts - ✗ sin sangría francesa detectada
      • Análisis... : 5.0 pts - ✓ Contiene gráficos y/o tablas
   📈 TOTAL: 29.0 pts
```

## Estructura de carpetas

```
./
├── canvas_autograder.py          # Script principal
├── entregas_tarea3/              # Carpeta de descargas
│   ├── 12345_documento.pdf       # Archivos descargados
│   └── reporte_calificaciones_*.json  # Reportes generados
└── README_CANVAS_AUTOGRADER.md   # Este archivo
```

## Mapeo de criterios

El script detecta automáticamente los criterios de la rúbrica buscando palabras clave:

| Criterio interno | Palabras clave buscadas |
|-----------------|------------------------|
| `presentacion` | presentación, portada, formato |
| `estructura` | estructura, organización, índice |
| `congruencia` | congruencia, pertinencia, tema |
| `puntualidad` | puntualidad, tiempo, entrega |
| `fundamentacion` | fundamentación, fuentes, referencias |
| `analisis` | análisis, interpretación, gráficos |

## Detección de contenido PIB

El script busca estas palabras clave para determinar si el contenido trata sobre PIB:

- pib, producto interno bruto, gdp
- cálculo del pib, método del gasto, método del ingreso
- valor agregado, demanda agregada
- consumo privado, inversión bruta, gasto público
- exportaciones netas, balanza comercial
- renta nacional, cuentas nacionales

## Seguridad

⚠️ **Importante**: El token de API tiene acceso completo a tu cuenta de Canvas. 

- No compartas el script con el token incluido
- Regenera el token si sospechas que fue comprometido
- El token se puede regenerar en: Canvas → Configuración → Token de acceso

## Solución de problemas

### Error: "La tarea no tiene una rúbrica asociada"

Asegúrate de que la tarea tenga una rúbrica configurada en Canvas antes de ejecutar el script.

### Error de conexión

Verifica:
- Tu conexión a internet
- Que el token de API sea válido
- Que tengas permisos de profesor/TA en el curso

### Archivo no soportado

El script solo procesa archivos PDF y DOCX. Otros formatos serán saltados.

## Personalización

### Cambiar palabras clave de PIB

Edita la lista `PIB_KEYWORDS` al inicio del script:

```python
PIB_KEYWORDS = [
    'pib', 'producto interno bruto', 
    # Añade más palabras clave aquí
]
```

### Ajustar detección de portada

Modifica el método `_detect_cover_page()` para cambiar los indicadores de portada.

## Contacto

Script generado para automatización académica en USMP.
