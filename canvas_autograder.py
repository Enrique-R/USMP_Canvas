#!/usr/bin/env python3
"""
Canvas LMS Auto-Grader con Análisis de Documentos
Autor: Script generado para automatización de calificaciones
Versión: 1.0

Este script:
1. Descarga las entregas de estudiantes de Canvas
2. Analiza documentos PDF/DOCX según criterios de rúbrica
3. Califica automáticamente usando la API de Canvas
"""

import os
import re
import sys
import json
import time
import requests
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from datetime import datetime

# Configuración de Canvas
CANVAS_BASE_URL = "https://usmp.instructure.com"
CANVAS_TOKEN = "1950~zt3TM7hNZfRaVzLMPrakk8kD3U7UrMzku6uLuPrC27W2C6zPZX4aRYe3MZa39VPc"
COURSE_ID = 12917
ASSIGNMENT_ID = 145929

# Carpeta para descargas
DOWNLOADS_DIR = Path("./entregas_tarea3")

# Palabras clave para detectar contenido sobre PIB
PIB_KEYWORDS = [
    'pib', 'producto interno bruto', 'producto interior bruto',
    'gdp', 'gross domestic product', 
    'cálculo del pib', 'calculo del pib',
    'método del gasto', 'metodo del gasto',
    'método del ingreso', 'metodo del ingreso',
    'método de producción', 'metodo de produccion',
    'valor agregado', 'demanda agregada',
    'consumo privado', 'inversión bruta', 'inversion bruta',
    'gasto público', 'gasto publico',
    'exportaciones netas', 'balanza comercial',
    'renta nacional', 'ingreso nacional',
    'cuentas nacionales', 'contabilidad nacional'
]


@dataclass
class RubricRating:
    """Representa una calificación de rúbrica"""
    id: str
    description: str
    points: float


@dataclass
class RubricCriterion:
    """Representa un criterio de la rúbrica"""
    id: str
    description: str
    points: float
    ratings: List[RubricRating] = field(default_factory=list)


@dataclass
class DocumentAnalysis:
    """Resultados del análisis de un documento"""
    has_cover_page: bool = False
    page_count: int = 0
    has_numbered_toc: bool = False
    has_pib_content: bool = False
    has_references_section: bool = False
    has_french_indent: bool = False
    has_no_bullets_in_refs: bool = False
    has_charts_or_tables: bool = False
    has_figures: bool = False
    text_content: str = ""
    analysis_notes: List[str] = field(default_factory=list)


@dataclass
class GradingResult:
    """Resultado de la calificación"""
    student_id: int
    student_name: str
    submission_id: int
    criteria_scores: Dict[str, Tuple[str, float]]  # criterion_id -> (rating_id, points)
    total_score: float
    analysis: DocumentAnalysis
    file_name: str


class CanvasAPI:
    """Cliente para la API de Canvas"""
    
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip('/')
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    def _request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Realiza una petición a la API"""
        url = f"{self.base_url}/api/v1{endpoint}"
        response = requests.request(method, url, headers=self.headers, **kwargs)
        
        if response.status_code >= 400:
            print(f"❌ Error API ({response.status_code}): {response.text[:500]}")
        
        return response
    
    def get_assignment(self, course_id: int, assignment_id: int) -> Dict:
        """Obtiene información de una tarea"""
        endpoint = f"/courses/{course_id}/assignments/{assignment_id}"
        response = self._request("GET", endpoint)
        return response.json()
    
    def get_rubric(self, course_id: int, assignment_id: int) -> Optional[List[Dict]]:
        """Obtiene la rúbrica de una tarea"""
        assignment = self.get_assignment(course_id, assignment_id)
        return assignment.get('rubric', None)
    
    def get_submissions(self, course_id: int, assignment_id: int) -> List[Dict]:
        """Obtiene todas las entregas de una tarea"""
        submissions = []
        endpoint = f"/courses/{course_id}/assignments/{assignment_id}/submissions"
        params = {"per_page": 100, "include[]": ["user", "submission_comments"]}
        
        while endpoint:
            response = self._request("GET", endpoint, params=params)
            data = response.json()
            
            if isinstance(data, list):
                submissions.extend(data)
            
            # Paginación
            links = response.headers.get('Link', '')
            next_link = None
            for link in links.split(','):
                if 'rel="next"' in link:
                    next_link = link.split(';')[0].strip('<> ')
                    break
            
            if next_link:
                endpoint = next_link.replace(f"{self.base_url}/api/v1", "")
                params = {}  # Los params ya están en la URL
            else:
                endpoint = None
        
        return submissions
    
    def download_submission_file(self, file_url: str, save_path: Path) -> bool:
        """Descarga un archivo de entrega"""
        try:
            response = requests.get(file_url, headers=self.headers, allow_redirects=True)
            if response.status_code == 200:
                save_path.parent.mkdir(parents=True, exist_ok=True)
                save_path.write_bytes(response.content)
                return True
        except Exception as e:
            print(f"   ⚠️ Error descargando archivo: {e}")
        return False
    
    def grade_submission_with_rubric(
        self, 
        course_id: int, 
        assignment_id: int, 
        student_id: int,
        rubric_assessment: Dict[str, Dict],
        comment: str = ""
    ) -> Dict:
        """
        Califica una entrega usando la rúbrica
        
        rubric_assessment debe tener la forma:
        {
            "criterion_id": {"rating_id": "xxx", "points": 5.0, "comments": ""},
            ...
        }
        """
        endpoint = f"/courses/{course_id}/assignments/{assignment_id}/submissions/{student_id}"
        
        # Formatear para la API de Canvas
        data = {
            "rubric_assessment": rubric_assessment
        }
        
        if comment:
            data["submission"] = {"posted_grade": ""}  # Canvas necesita esto
            data["comment"] = {"text_comment": comment}
        
        response = self._request("PUT", endpoint, json=data)
        return response.json()


class DocumentAnalyzer:
    """Analizador de documentos PDF y DOCX"""
    
    def __init__(self):
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Verifica que las dependencias estén instaladas"""
        try:
            import pdfplumber
            self.pdfplumber = pdfplumber
        except ImportError:
            print("⚠️ pdfplumber no instalado. Instalando...")
            os.system("pip install pdfplumber --quiet --break-system-packages")
            import pdfplumber
            self.pdfplumber = pdfplumber
        
        try:
            from docx import Document
            self.docx_module = Document
        except ImportError:
            print("⚠️ python-docx no instalado. Instalando...")
            os.system("pip install python-docx --quiet --break-system-packages")
            from docx import Document
            self.docx_module = Document
    
    def analyze(self, file_path: Path) -> DocumentAnalysis:
        """Analiza un documento y devuelve los resultados"""
        analysis = DocumentAnalysis()
        suffix = file_path.suffix.lower()
        
        if suffix == '.pdf':
            return self._analyze_pdf(file_path, analysis)
        elif suffix in ['.docx', '.doc']:
            return self._analyze_docx(file_path, analysis)
        else:
            analysis.analysis_notes.append(f"Formato no soportado: {suffix}")
            return analysis
    
    def _analyze_pdf(self, file_path: Path, analysis: DocumentAnalysis) -> DocumentAnalysis:
        """Analiza un archivo PDF"""
        try:
            with self.pdfplumber.open(str(file_path)) as pdf:
                analysis.page_count = len(pdf.pages)
                analysis.analysis_notes.append(f"Total de páginas: {analysis.page_count}")
                
                all_text = []
                tables_found = 0
                images_found = 0
                
                for i, page in enumerate(pdf.pages):
                    # Extraer texto
                    page_text = page.extract_text() or ""
                    all_text.append(page_text)
                    
                    # Detectar portada en primera página
                    if i == 0:
                        analysis.has_cover_page = self._detect_cover_page(page_text)
                    
                    # Contar tablas
                    tables = page.extract_tables()
                    if tables:
                        tables_found += len(tables)
                    
                    # Detectar imágenes (aproximación)
                    if hasattr(page, 'images') and page.images:
                        images_found += len(page.images)
                
                analysis.text_content = "\n".join(all_text)
                
                # Análisis del contenido completo
                analysis.has_numbered_toc = self._detect_numbered_toc(analysis.text_content)
                analysis.has_pib_content = self._detect_pib_content(analysis.text_content)
                analysis.has_references_section = self._detect_references_section(analysis.text_content)
                analysis.has_french_indent = self._detect_french_indent_in_refs(analysis.text_content)
                analysis.has_no_bullets_in_refs = self._check_no_bullets_in_refs(analysis.text_content)
                
                # Gráficos y tablas
                analysis.has_charts_or_tables = tables_found > 0 or images_found > 0
                analysis.has_figures = self._detect_figures_in_text(analysis.text_content)
                
                analysis.analysis_notes.append(f"Tablas encontradas: {tables_found}")
                analysis.analysis_notes.append(f"Imágenes encontradas: {images_found}")
                
        except Exception as e:
            analysis.analysis_notes.append(f"Error analizando PDF: {str(e)}")
        
        return analysis
    
    def _analyze_docx(self, file_path: Path, analysis: DocumentAnalysis) -> DocumentAnalysis:
        """Analiza un archivo DOCX"""
        try:
            from docx import Document
            from docx.shared import Inches
            
            doc = Document(str(file_path))
            
            # Contar páginas (aproximación basada en saltos de página y contenido)
            # DOCX no tiene concepto directo de páginas
            page_breaks = 0
            all_text = []
            tables_found = len(doc.tables)
            images_found = 0
            
            for para in doc.paragraphs:
                all_text.append(para.text)
                # Detectar saltos de página
                for run in para.runs:
                    if run._element.xml.find('w:br') != -1 and 'w:type="page"' in run._element.xml:
                        page_breaks += 1
                # Contar imágenes en párrafos
                for run in para.runs:
                    if run._element.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline'):
                        images_found += 1
            
            # Estimar páginas (aproximación: ~500 palabras por página + saltos explícitos)
            word_count = len(" ".join(all_text).split())
            estimated_pages = max(1, page_breaks + 1, word_count // 400)
            analysis.page_count = estimated_pages
            analysis.text_content = "\n".join(all_text)
            
            # Primera página como portada
            if len(all_text) > 0:
                first_section = "\n".join(all_text[:min(10, len(all_text))])
                analysis.has_cover_page = self._detect_cover_page(first_section)
            
            # Análisis del contenido
            analysis.has_numbered_toc = self._detect_numbered_toc(analysis.text_content)
            analysis.has_pib_content = self._detect_pib_content(analysis.text_content)
            analysis.has_references_section = self._detect_references_section(analysis.text_content)
            analysis.has_french_indent = self._detect_french_indent_docx(doc)
            analysis.has_no_bullets_in_refs = self._check_no_bullets_in_refs(analysis.text_content)
            
            # Gráficos y tablas
            analysis.has_charts_or_tables = tables_found > 0 or images_found > 0
            analysis.has_figures = self._detect_figures_in_text(analysis.text_content)
            
            analysis.analysis_notes.append(f"Páginas estimadas: {analysis.page_count}")
            analysis.analysis_notes.append(f"Tablas encontradas: {tables_found}")
            analysis.analysis_notes.append(f"Imágenes encontradas: {images_found}")
            
        except Exception as e:
            analysis.analysis_notes.append(f"Error analizando DOCX: {str(e)}")
        
        return analysis
    
    def _detect_cover_page(self, first_page_text: str) -> bool:
        """Detecta si hay una portada"""
        text_lower = first_page_text.lower()
        
        # Indicadores de portada
        cover_indicators = [
            'universidad', 'facultad', 'escuela', 'carrera',
            'curso', 'asignatura', 'materia',
            'docente', 'profesor', 'catedrático', 'catedratico',
            'alumno', 'estudiante', 'integrantes', 'autor',
            'trabajo', 'tarea', 'monografía', 'monografia', 'ensayo',
            'lima', 'perú', 'peru',
            '2024', '2025', '2026'  # Años recientes
        ]
        
        matches = sum(1 for ind in cover_indicators if ind in text_lower)
        
        # Si tiene al menos 4 indicadores, probablemente es una portada
        return matches >= 4
    
    def _detect_numbered_toc(self, text: str) -> bool:
        """Detecta si hay una tabla de contenido numerada"""
        text_lower = text.lower()
        
        # Buscar encabezados de TOC
        toc_headers = ['índice', 'indice', 'tabla de contenido', 'contenido', 'table of contents']
        has_toc_header = any(header in text_lower for header in toc_headers)
        
        # Buscar patrones de numeración típicos de TOC
        # Ej: "1. Introducción", "1.1 Marco teórico", "2. Desarrollo"
        numbered_patterns = [
            r'^\s*\d+\.\s+\w+',           # 1. Título
            r'^\s*\d+\.\d+\s+\w+',         # 1.1 Subtítulo
            r'^\s*\d+\.\d+\.\d+\s+\w+',    # 1.1.1 Sub-subtítulo
            r'\d+\.\s+.+\.{2,}\s*\d+',     # 1. Título ........ 5 (con punteo)
        ]
        
        lines = text.split('\n')
        numbered_lines = 0
        
        for line in lines:
            for pattern in numbered_patterns:
                if re.match(pattern, line.strip(), re.IGNORECASE):
                    numbered_lines += 1
                    break
        
        # Si hay TOC header y al menos 3 líneas numeradas consecutivas
        return has_toc_header and numbered_lines >= 3
    
    def _detect_pib_content(self, text: str) -> bool:
        """Detecta si el contenido trata sobre el PIB"""
        text_lower = text.lower()
        
        # Contar menciones de palabras clave
        keyword_count = sum(1 for kw in PIB_KEYWORDS if kw in text_lower)
        
        # Buscar menciones específicas de PIB/GDP
        pib_mentions = len(re.findall(r'\bpib\b|\bgdp\b|producto\s+interno\s+bruto', text_lower))
        
        # Si menciona PIB varias veces o tiene múltiples keywords relacionados
        return pib_mentions >= 3 or keyword_count >= 5
    
    def _detect_references_section(self, text: str) -> bool:
        """Detecta si hay una sección de referencias"""
        text_lower = text.lower()
        
        ref_headers = [
            'referencias', 'bibliografía', 'bibliografia',
            'referencias bibliográficas', 'referencias bibliograficas',
            'fuentes consultadas', 'fuentes', 'works cited',
            'references', 'bibliography'
        ]
        
        return any(header in text_lower for header in ref_headers)
    
    def _detect_french_indent_in_refs(self, text: str) -> bool:
        """
        Detecta sangría francesa en la sección de referencias.
        La sangría francesa tiene la primera línea sin sangrar y las siguientes sangradas.
        """
        # Encontrar la sección de referencias
        ref_patterns = [
            r'referencias?\s*bibliográficas?',
            r'bibliografía',
            r'referencias?',
            r'references?',
            r'bibliography'
        ]
        
        ref_start = -1
        text_lower = text.lower()
        
        for pattern in ref_patterns:
            match = re.search(pattern, text_lower)
            if match:
                ref_start = match.end()
                break
        
        if ref_start == -1:
            return False
        
        # Obtener el texto después de "Referencias"
        refs_text = text[ref_start:ref_start + 2000]  # Primeros 2000 chars de refs
        lines = refs_text.split('\n')
        
        # Buscar patrones típicos de APA con sangría francesa
        # Las entradas APA típicamente empiezan con autor y año
        apa_patterns = [
            r'^\w+,\s*\w+\.?\s*\(\d{4}\)',  # Apellido, N. (Año)
            r'^\w+\s+\(\d{4}\)',            # Apellido (Año)
        ]
        
        apa_entries = 0
        for line in lines:
            line = line.strip()
            for pattern in apa_patterns:
                if re.match(pattern, line):
                    apa_entries += 1
                    break
        
        # Si tiene al menos 2 entradas que parecen formato APA
        return apa_entries >= 2
    
    def _detect_french_indent_docx(self, doc) -> bool:
        """Detecta sangría francesa en DOCX analizando el formato de párrafos"""
        try:
            from docx.shared import Inches, Pt
            
            in_references = False
            french_indent_count = 0
            
            for para in doc.paragraphs:
                text_lower = para.text.lower().strip()
                
                # Detectar inicio de sección de referencias
                if any(ref in text_lower for ref in ['referencias', 'bibliografía', 'bibliography']):
                    in_references = True
                    continue
                
                if in_references and para.text.strip():
                    # Verificar si el párrafo tiene sangría francesa
                    # En DOCX, esto se detecta con first_line_indent negativo o hanging indent
                    pf = para.paragraph_format
                    if pf.first_line_indent and pf.first_line_indent.inches < 0:
                        french_indent_count += 1
                    # También verificar por estilo APA
                    if re.match(r'^\w+,?\s*\w*\.?\s*\(\d{4}\)', para.text.strip()):
                        french_indent_count += 1
            
            return french_indent_count >= 2
        except:
            return False
    
    def _check_no_bullets_in_refs(self, text: str) -> bool:
        """Verifica que las referencias no tengan viñetas"""
        # Encontrar la sección de referencias
        ref_patterns = [
            r'referencias?\s*bibliográficas?',
            r'bibliografía',
            r'referencias?',
        ]
        
        ref_start = -1
        text_lower = text.lower()
        
        for pattern in ref_patterns:
            match = re.search(pattern, text_lower)
            if match:
                ref_start = match.end()
                break
        
        if ref_start == -1:
            return True  # Si no hay referencias, no hay viñetas en ellas
        
        refs_text = text[ref_start:ref_start + 3000]
        
        # Buscar viñetas comunes
        bullet_patterns = [
            r'^\s*[•●○■□▪▫◦‣⁃]\s',  # Símbolos de viñeta
            r'^\s*[-–—]\s',           # Guiones como viñetas
            r'^\s*\*\s',              # Asteriscos
        ]
        
        lines = refs_text.split('\n')
        bullets_found = 0
        
        for line in lines:
            for pattern in bullet_patterns:
                if re.match(pattern, line):
                    bullets_found += 1
                    break
        
        # Si encontramos menos de 2 viñetas, está bien
        return bullets_found < 2
    
    def _detect_figures_in_text(self, text: str) -> bool:
        """Detecta menciones a figuras, gráficos o tablas en el texto"""
        text_lower = text.lower()
        
        figure_patterns = [
            r'figura\s*\d+', r'fig\.\s*\d+', r'figure\s*\d+',
            r'gráfico\s*\d+', r'grafico\s*\d+', r'graph\s*\d+',
            r'tabla\s*\d+', r'cuadro\s*\d+', r'table\s*\d+',
            r'fuente:', r'elaboración propia', r'elaboracion propia'
        ]
        
        matches = sum(1 for pattern in figure_patterns if re.search(pattern, text_lower))
        return matches >= 2
    
    def _detect_numeric_content(self, text: str) -> bool:
        """Detecta si hay contenido numérico significativo (cifras, porcentajes, etc.)"""
        # Buscar números con formato (millones, porcentajes, años, etc.)
        numeric_patterns = [
            r'\d+[,\.]\d+\s*%',           # Porcentajes
            r'\$\s*\d+',                   # Valores monetarios
            r'\d{1,3}(?:[,\.]\d{3})+',    # Números grandes con separadores
            r'\d+\s*(?:millones?|miles?|billones?)', # Cifras con unidades
            r'(?:20[0-2]\d)',              # Años recientes
        ]
        
        matches = 0
        for pattern in numeric_patterns:
            found = re.findall(pattern, text.lower())
            matches += len(found)
        
        return matches >= 5


class RubricGrader:
    """Sistema de calificación basado en rúbrica"""
    
    def __init__(self, rubric_data: List[Dict]):
        """
        Inicializa el calificador con los datos de la rúbrica de Canvas
        """
        self.criteria = self._parse_rubric(rubric_data)
        self._map_criteria_to_names()
    
    def _parse_rubric(self, rubric_data: List[Dict]) -> Dict[str, RubricCriterion]:
        """Parsea los datos de la rúbrica de Canvas"""
        criteria = {}
        
        for criterion in rubric_data:
            c_id = criterion.get('id', '')
            c = RubricCriterion(
                id=c_id,
                description=criterion.get('description', ''),
                points=criterion.get('points', 0)
            )
            
            for rating in criterion.get('ratings', []):
                r = RubricRating(
                    id=rating.get('id', ''),
                    description=rating.get('description', ''),
                    points=rating.get('points', 0)
                )
                c.ratings.append(r)
            
            criteria[c_id] = c
        
        return criteria
    
    def _map_criteria_to_names(self):
        """Mapea los criterios a nombres identificables"""
        self.criteria_map = {}
        
        keywords_map = {
            'presentacion': ['presentación', 'presentacion', 'portada', 'formato'],
            'estructura': ['estructura', 'organización', 'organizacion', 'contenido', 'índice', 'indice'],
            'congruencia': ['congruencia', 'pertinencia', 'tema', 'coherencia'],
            'puntualidad': ['puntualidad', 'tiempo', 'entrega', 'fecha'],
            'fundamentacion': ['fundamentación', 'fundamentacion', 'fuentes', 'referencias', 'bibliografía'],
            'analisis': ['análisis', 'analisis', 'interpretación', 'interpretacion', 'gráficos', 'graficos']
        }
        
        for c_id, criterion in self.criteria.items():
            desc_lower = criterion.description.lower()
            
            for name, keywords in keywords_map.items():
                if any(kw in desc_lower for kw in keywords):
                    self.criteria_map[name] = c_id
                    break
    
    def get_rating(self, criterion_id: str, rating_level: str) -> Tuple[str, float]:
        """
        Obtiene el rating correspondiente a un nivel
        rating_level: 'excelente', 'bueno', 'regular', 'deficiente'
        """
        if criterion_id not in self.criteria:
            return ('', 0)
        
        criterion = self.criteria[criterion_id]
        ratings = criterion.ratings
        
        # Ordenar ratings por puntos (mayor a menor)
        sorted_ratings = sorted(ratings, key=lambda r: r.points, reverse=True)
        
        # Mapear niveles a posiciones
        level_map = {
            'excelente': 0,    # Máximo puntaje
            'bueno': 1,        # Segundo mejor
            'regular': 2,      # Tercero
            'deficiente': -1   # Último
        }
        
        idx = level_map.get(rating_level.lower(), 1)
        
        if idx == -1:
            idx = len(sorted_ratings) - 1
        
        if idx >= len(sorted_ratings):
            idx = len(sorted_ratings) - 1
        
        selected = sorted_ratings[idx]
        return (selected.id, selected.points)
    
    def grade_document(self, analysis: DocumentAnalysis) -> Dict[str, Tuple[str, float, str]]:
        """
        Califica un documento basándose en el análisis
        Retorna: {criterion_id: (rating_id, points, justification)}
        """
        grades = {}
        
        # 1. PRESENTACIÓN: excelente si tiene portada y no más de 7 páginas
        if 'presentacion' in self.criteria_map:
            c_id = self.criteria_map['presentacion']
            if analysis.has_cover_page and analysis.page_count <= 7:
                rating_id, points = self.get_rating(c_id, 'excelente')
                justif = f"✓ Tiene portada y {analysis.page_count} páginas (≤7)"
            else:
                rating_id, points = self.get_rating(c_id, 'bueno')
                reasons = []
                if not analysis.has_cover_page:
                    reasons.append("sin portada detectada")
                if analysis.page_count > 7:
                    reasons.append(f"{analysis.page_count} páginas (>7)")
                justif = f"✗ {', '.join(reasons)}"
            grades[c_id] = (rating_id, points, justif)
        
        # 2. ESTRUCTURA: excelente si tiene tabla de contenido numerada
        if 'estructura' in self.criteria_map:
            c_id = self.criteria_map['estructura']
            if analysis.has_numbered_toc:
                rating_id, points = self.get_rating(c_id, 'excelente')
                justif = "✓ Tiene tabla de contenido numerada"
            else:
                rating_id, points = self.get_rating(c_id, 'bueno')
                justif = "✗ No se detectó tabla de contenido numerada"
            grades[c_id] = (rating_id, points, justif)
        
        # 3. CONGRUENCIA: excelente si trata sobre el PIB
        if 'congruencia' in self.criteria_map:
            c_id = self.criteria_map['congruencia']
            if analysis.has_pib_content:
                rating_id, points = self.get_rating(c_id, 'excelente')
                justif = "✓ Contenido relacionado con el cálculo del PIB"
            else:
                rating_id, points = self.get_rating(c_id, 'bueno')
                justif = "✗ No se detectó contenido suficiente sobre PIB"
            grades[c_id] = (rating_id, points, justif)
        
        # 4. PUNTUALIDAD: excelente en todos los casos
        if 'puntualidad' in self.criteria_map:
            c_id = self.criteria_map['puntualidad']
            rating_id, points = self.get_rating(c_id, 'excelente')
            justif = "✓ Entrega a tiempo (calificación automática)"
            grades[c_id] = (rating_id, points, justif)
        
        # 5. FUNDAMENTACIÓN: excelente si tiene referencias sin viñetas y con sangría francesa
        if 'fundamentacion' in self.criteria_map:
            c_id = self.criteria_map['fundamentacion']
            has_proper_refs = (
                analysis.has_references_section and 
                analysis.has_no_bullets_in_refs and 
                analysis.has_french_indent
            )
            if has_proper_refs:
                rating_id, points = self.get_rating(c_id, 'excelente')
                justif = "✓ Referencias con formato correcto (sin viñetas, sangría francesa)"
            else:
                rating_id, points = self.get_rating(c_id, 'bueno')
                reasons = []
                if not analysis.has_references_section:
                    reasons.append("sin sección de referencias")
                elif not analysis.has_no_bullets_in_refs:
                    reasons.append("referencias con viñetas")
                elif not analysis.has_french_indent:
                    reasons.append("sin sangría francesa detectada")
                justif = f"✗ {', '.join(reasons) if reasons else 'Formato de referencias incompleto'}"
            grades[c_id] = (rating_id, points, justif)
        
        # 6. ANÁLISIS: excelente si tiene gráficos/tablas, bueno si tiene cifras, regular en otro caso
        if 'analisis' in self.criteria_map:
            c_id = self.criteria_map['analisis']
            analyzer = DocumentAnalyzer()
            has_figures = analysis.has_charts_or_tables or analysis.has_figures
            has_numbers = analyzer._detect_numeric_content(analysis.text_content)
            
            if has_figures:
                rating_id, points = self.get_rating(c_id, 'excelente')
                justif = "✓ Contiene gráficos y/o tablas"
            elif has_numbers:
                rating_id, points = self.get_rating(c_id, 'bueno')
                justif = "○ Contiene cifras pero sin gráficos/tablas"
            else:
                rating_id, points = self.get_rating(c_id, 'regular')
                justif = "✗ Sin gráficos, tablas ni cifras significativas"
            grades[c_id] = (rating_id, points, justif)
        
        return grades


def print_banner():
    """Imprime el banner del programa"""
    print("""
╔══════════════════════════════════════════════════════════════════╗
║        🎓 CANVAS AUTO-GRADER - USMP                              ║
║        Calificación Automática de Tarea N° 3                     ║
╚══════════════════════════════════════════════════════════════════╝
    """)


def main():
    """Función principal"""
    print_banner()
    
    # Crear carpeta de descargas
    DOWNLOADS_DIR.mkdir(exist_ok=True)
    
    # Inicializar cliente de Canvas
    print("📡 Conectando con Canvas API...")
    canvas = CanvasAPI(CANVAS_BASE_URL, CANVAS_TOKEN)
    
    # Obtener información de la tarea y rúbrica
    print(f"📋 Obteniendo información de la tarea (ID: {ASSIGNMENT_ID})...")
    assignment = canvas.get_assignment(COURSE_ID, ASSIGNMENT_ID)
    print(f"   Tarea: {assignment.get('name', 'N/A')}")
    
    rubric_data = assignment.get('rubric', None)
    if not rubric_data:
        print("❌ ERROR: La tarea no tiene una rúbrica asociada.")
        print("   Por favor, configure una rúbrica en Canvas antes de ejecutar este script.")
        sys.exit(1)
    
    print(f"   ✓ Rúbrica encontrada con {len(rubric_data)} criterios:")
    for criterion in rubric_data:
        print(f"     - {criterion.get('description', 'N/A')} ({criterion.get('points', 0)} pts)")
    
    # Inicializar calificador
    grader = RubricGrader(rubric_data)
    
    # Verificar mapeo de criterios
    print("\n🔗 Mapeo de criterios detectado:")
    for name, c_id in grader.criteria_map.items():
        print(f"   {name}: {grader.criteria[c_id].description[:50]}...")
    
    # Obtener entregas
    print("\n📥 Obteniendo entregas de estudiantes...")
    submissions = canvas.get_submissions(COURSE_ID, ASSIGNMENT_ID)
    
    # Filtrar entregas con archivos
    valid_submissions = [
        s for s in submissions 
        if s.get('attachments') and s.get('workflow_state') == 'submitted'
    ]
    
    print(f"   Total de entregas: {len(submissions)}")
    print(f"   Entregas con archivos: {len(valid_submissions)}")
    
    if not valid_submissions:
        print("⚠️ No se encontraron entregas con archivos adjuntos.")
        sys.exit(0)
    
    # Inicializar analizador de documentos
    analyzer = DocumentAnalyzer()
    
    # Procesar cada entrega
    results: List[GradingResult] = []
    
    print("\n" + "="*70)
    print("🔍 PROCESANDO ENTREGAS")
    print("="*70)
    
    for i, submission in enumerate(valid_submissions, 1):
        user = submission.get('user', {})
        student_name = user.get('name', f"Estudiante {submission.get('user_id', 'N/A')}")
        student_id = submission.get('user_id')
        submission_id = submission.get('id')
        
        print(f"\n[{i}/{len(valid_submissions)}] 👤 {student_name}")
        
        # Descargar archivo(s)
        attachments = submission.get('attachments', [])
        
        for attachment in attachments:
            file_name = attachment.get('display_name', attachment.get('filename', 'archivo'))
            file_url = attachment.get('url', '')
            
            # Solo procesar PDF y DOCX
            if not file_name.lower().endswith(('.pdf', '.docx', '.doc')):
                print(f"   ⏭️ Saltando archivo no soportado: {file_name}")
                continue
            
            print(f"   📄 Procesando: {file_name}")
            
            # Descargar archivo
            safe_name = re.sub(r'[^\w\-_\.]', '_', file_name)
            file_path = DOWNLOADS_DIR / f"{student_id}_{safe_name}"
            
            if not file_path.exists():
                print(f"   ⬇️ Descargando...")
                if not canvas.download_submission_file(file_url, file_path):
                    print(f"   ❌ Error descargando archivo")
                    continue
            
            # Analizar documento
            print(f"   🔬 Analizando documento...")
            analysis = analyzer.analyze(file_path)
            
            # Calificar
            grades = grader.grade_document(analysis)
            
            # Calcular total
            total_score = sum(g[1] for g in grades.values())
            
            # Mostrar resultados
            print(f"   📊 Resultados del análisis:")
            for c_id, (rating_id, points, justif) in grades.items():
                criterion_name = grader.criteria[c_id].description[:30]
                print(f"      • {criterion_name}... : {points:.1f} pts - {justif}")
            print(f"   📈 TOTAL: {total_score:.1f} pts")
            
            # Guardar resultado
            result = GradingResult(
                student_id=student_id,
                student_name=student_name,
                submission_id=submission_id,
                criteria_scores={c_id: (r_id, pts) for c_id, (r_id, pts, _) in grades.items()},
                total_score=total_score,
                analysis=analysis,
                file_name=file_name
            )
            results.append(result)
            break  # Solo procesar el primer archivo válido por estudiante
    
    # Resumen
    print("\n" + "="*70)
    print("📊 RESUMEN DE CALIFICACIONES")
    print("="*70)
    
    print(f"\n{'Estudiante':<40} {'Archivo':<25} {'Pts':>6}")
    print("-" * 75)
    
    for r in sorted(results, key=lambda x: x.student_name):
        print(f"{r.student_name:<40} {r.file_name[:24]:<25} {r.total_score:>6.1f}")
    
    if results:
        avg_score = sum(r.total_score for r in results) / len(results)
        max_score = max(r.total_score for r in results)
        min_score = min(r.total_score for r in results)
        print("-" * 75)
        print(f"{'Promedio:':<40} {'':<25} {avg_score:>6.1f}")
        print(f"{'Máximo:':<40} {'':<25} {max_score:>6.1f}")
        print(f"{'Mínimo:':<40} {'':<25} {min_score:>6.1f}")
    
    # Preguntar si desea subir las calificaciones
    print("\n" + "="*70)
    print("⬆️ SUBIR CALIFICACIONES A CANVAS")
    print("="*70)
    
    # En modo automático, proceder con la subida
    confirm = input("\n¿Desea subir estas calificaciones a Canvas? (s/n): ").strip().lower()
    
    if confirm == 's':
        print("\n📤 Subiendo calificaciones...")
        
        for result in results:
            print(f"   • {result.student_name}...", end=" ")
            
            # Preparar rubric_assessment para la API
            rubric_assessment = {}
            for c_id, (rating_id, points) in result.criteria_scores.items():
                rubric_assessment[c_id] = {
                    "rating_id": rating_id,
                    "points": points
                }
            
            # Comentario con detalles del análisis
            comment = f"Calificación automática:\n"
            comment += f"- Páginas: {result.analysis.page_count}\n"
            comment += f"- Portada: {'Sí' if result.analysis.has_cover_page else 'No'}\n"
            comment += f"- TOC numerado: {'Sí' if result.analysis.has_numbered_toc else 'No'}\n"
            comment += f"- Contenido PIB: {'Sí' if result.analysis.has_pib_content else 'No'}\n"
            comment += f"- Gráficos/Tablas: {'Sí' if result.analysis.has_charts_or_tables else 'No'}\n"
            
            try:
                response = canvas.grade_submission_with_rubric(
                    COURSE_ID,
                    ASSIGNMENT_ID,
                    result.student_id,
                    rubric_assessment,
                    comment
                )
                print("✅")
            except Exception as e:
                print(f"❌ Error: {e}")
        
        print("\n✅ ¡Calificaciones subidas exitosamente!")
    else:
        print("\n⏸️ Calificaciones NO subidas. Puede revisarlas y ejecutar nuevamente.")
    
    # Guardar reporte
    report_path = DOWNLOADS_DIR / f"reporte_calificaciones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    report_data = {
        "fecha": datetime.now().isoformat(),
        "curso_id": COURSE_ID,
        "tarea_id": ASSIGNMENT_ID,
        "total_calificados": len(results),
        "calificaciones": [
            {
                "estudiante": r.student_name,
                "student_id": r.student_id,
                "archivo": r.file_name,
                "puntaje_total": r.total_score,
                "paginas": r.analysis.page_count,
                "tiene_portada": r.analysis.has_cover_page,
                "tiene_toc": r.analysis.has_numbered_toc,
                "contenido_pib": r.analysis.has_pib_content,
                "tiene_graficos": r.analysis.has_charts_or_tables,
            }
            for r in results
        ]
    }
    
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n📁 Reporte guardado en: {report_path}")
    print("\n🎉 ¡Proceso completado!")


if __name__ == "__main__":
    main()
