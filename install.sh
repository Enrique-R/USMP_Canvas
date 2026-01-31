#!/bin/bash
# Instalador rápido para Canvas Auto-Grader
# Ejecutar: bash install.sh

echo "🎓 Instalando Canvas Auto-Grader..."
echo "=================================="

# Verificar Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 no está instalado"
    echo "   Por favor instala Python 3.8 o superior"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "✅ Python $PYTHON_VERSION detectado"

# Instalar dependencias
echo ""
echo "📦 Instalando dependencias..."
pip3 install requests pdfplumber python-docx --quiet

if [ $? -eq 0 ]; then
    echo "✅ Dependencias instaladas correctamente"
else
    echo "❌ Error instalando dependencias"
    exit 1
fi

# Crear carpeta de entregas
mkdir -p entregas_tarea3
echo "✅ Carpeta 'entregas_tarea3' creada"

# Hacer ejecutable el script principal
chmod +x canvas_autograder.py
echo "✅ Script configurado como ejecutable"

echo ""
echo "=================================="
echo "✅ Instalación completada!"
echo ""
echo "Para ejecutar:"
echo "  python3 canvas_autograder.py"
echo ""
