# Cliente Python Resiliente y Harness de Benchmarks para Ollama Local

Código complementario y harness de medición empírica reproducible para la receta de StackPractices:
**[Ejecuta LLMs localmente con Ollama para inferencia privada](https://stackpractices.com/es/recipes/python-ollama-local-llm/)** (Inglés: **[Run LLMs Locally with Ollama for Private Inference](https://stackpractices.com/recipes/python-ollama-local-llm/)**).

## Resumen

Este repositorio incluye:
1. `client.py`: Implementación para backend sobre `ollama.Client` con comprobación de salud (`httpx.ConnectError`), streaming con telemetría de throughput (`tokens/segundo`), salidas estructuradas con esquemas de Pydantic v2, bucle cerrado de tool calling y gestión de memoria con `keep_alive`.
2. `benchmark_harness.py`: Script ejecutable de medición empírica sobre una instancia local de Ollama que registra corridas crudas y medianas para:
   - Tiempo hasta el primer token (TTFT): arranque en frío vs modelo residente caliente
   - Velocidad de generación: texto libre vs decodificación restringida por gramática con Pydantic
   - Huella de VRAM por ventana de contexto (`num_ctx`: 2048, 8192, 16384)
3. `benchmark-results.json`: Dataset versionado con metadatos de hardware, digest del modelo y lecturas crudas.
4. `render_benchmark_svgs.py`: Renderizador que compila `benchmark-results.json` en los SVGs de evidencia visual responsive sin literales de medición hardcodeados.
5. `test_client.py`: Suite de tests que valida el manejo de errores de conexión, aritmética de telemetría, esquemas Pydantic y pruebas de sabotaje discriminante.

## Entorno y Metodología

- **Sistema Operativo**: Windows 11 (NT 10.0.26300)
- **CPU**: AMD Ryzen 9 9950X3D 16-Core Processor
- **RAM**: 64 GB DDR5
- **GPU**: NVIDIA GeForce RTX 5070 Ti (16.303 MiB VRAM, Driver 621.47, CUDA 13.5)
- **Runtime Ollama**: v0.40.17
- **Modelo**: `llama3.2:3b` (Q4_K_M, Digest: `a80c4f17acd5`)
- **Python**: 3.15.2 con `ollama==0.6.5` y `pydantic==2.14.3`

## Uso Rápido

### 1. Instalar Dependencias

```bash
pip install -r requirements.txt
```

### 2. Verificar Daemon de Ollama

Asegúrate de que Ollama esté en ejecución con el modelo de referencia descargado:

```bash
ollama serve
ollama pull llama3.2:3b
```

### 3. Ejecutar el Cliente

```bash
python client.py
```

### 4. Ejecutar el Harness de Benchmarks

Para reproducir las mediciones y regenerar `benchmark-results.json`:

```bash
python benchmark_harness.py
```

### 5. Renderizar los SVGs de Evidencia desde el Dataset

```bash
python render_benchmark_svgs.py
```

### 6. Ejecutar la Suite de Pruebas

```bash
pytest test_client.py -v
```
