# Patrón Partial Class — Companion

Companion ejecutable del patrón de StackPractices
[Partial Class Pattern](https://stackpractices.com/es/patterns/partial-class-pattern/).

Este companion no solo muestra la sintaxis. Demuestra las dos afirmaciones sobre
las que se sostiene el patrón:

1. el compilador de C# fusiona las declaraciones parciales en un solo tipo —
   verificado con un probe de reflection, no afirmado en prosa;
2. qué código sobrevive a la regeneración se decide por dónde vive — verificado
   con un drill que regenera el scaffold y hashea los archivos antes y después.

También mide dónde Java, Python y JavaScript dejan de ser equivalentes:
errores de compilación, `AttributeError` y `TypeError` capturados de probes reales.

## Requisitos

- .NET SDK 8.0 o posterior. Si `dotnet` no está en el `PATH`, define
  `DOTNET_ROOT` al directorio de instalación del SDK (el que contiene
  `dotnet.exe` / `dotnet`).
- JDK 17+ (`javac` y `java` en el `PATH`).
- Python 3.11+.
- Node.js 18+.

## Inicio rápido

```bash
python scripts/run_all.py     # ejecuta todos los probes, regenera outputs/, escribe evidence/language-boundary.csv
python tests/test_companion.py  # chequeos de consistencia sobre los artefactos (21 checks)
```

`run_all.py` sale con código distinto de cero si alguna afirmación deja de ser
cierta — una corrida en verde significa 16 checks superados, incluidos controles
negativos que DEBEN fallar la compilación.

Nota de entorno: evidencia capturada con .NET SDK 8.0.428 en Windows. El número
de líneas del `RegexGenerator.g.cs` generado puede variar ligeramente con otras
builds del SDK; todo lo demás es byte-estable entre corridas.

## Estructura

| Ruta | Qué es |
| --- | --- |
| `csharp/` | Proyecto .NET 8: parciales de `Customer` (generado + custom), `Order` dividido por responsabilidad, probe de reflection |
| `csharp/Customer.custom.cs` | mitad escrita a mano; usa `[GeneratedRegex]`, así que el SDK de .NET escribe un tercer fragmento al compilar |
| `scripts/scaffold_customer.py` | sustituto determinista de un scaffolder real; reescribe `Customer.generated.cs` desde cero en cada corrida |
| `scripts/regeneration_drill.py` | el experimento central: archivo custom vs edición de control dentro del archivo generado |
| `scripts/run_all.py` | regenera todos los artefactos con aserciones |
| `java/` | probes de frontera con herencia, incluido `InvalidProbe.java` que NO DEBE compilar |
| `python/` | probe de frontera con monkey-patch: `AttributeError` antes del import del patch, llamada funcionando después |
| `node/` | probe de frontera con extensión de prototipo: `TypeError` antes del require del patch |
| `outputs/` | outputs de los probes, regenerados byte a byte en cada corrida en verde |
| `evidence/language-boundary.csv` | matriz de capacidades; cada fila cita el output del probe que la verifica |
| `tests/test_companion.py` | chequeos de consistencia de los artefactos |

## Qué demuestra cada output

- `outputs/merged-type-reflection.txt` — un solo tipo `Customer` en el ensamblado;
  `Id` (escrito en el archivo generado) e `IsValidEmail` (escrito en el archivo
  custom) comparten el mismo `DeclaringType`. Esa es la fusión, medida.
- `outputs/regeneration-drill.txt` — `Customer.custom.cs` sobrevive la
  regeneración byte a byte mientras el mismo método inyectado dentro de
  `Customer.generated.cs` es destruido. Experimento de control incluido.
- `outputs/source-generator-files.txt` — el propio generador de regex del SDK
  de .NET emite un tercer fragmento de `partial class Customer` durante la
  compilación. Así usa el patrón el .NET moderno: tú declaras la firma, la
  build escribe la implementación.
- `outputs/java-boundary.txt` — la herencia mantiene la lógica custom en un
  tipo distinto, y la base generada no puede llamarla: `cannot find symbol`.
- `outputs/python-boundary.txt` / `outputs/js-boundary.txt` — el parcheo en
  runtime solo funciona si el módulo del patch se ejecutó antes; nada lo
  comprueba por adelantado.
