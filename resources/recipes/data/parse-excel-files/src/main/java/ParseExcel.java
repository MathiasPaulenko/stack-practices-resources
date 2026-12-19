import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.FileInputStream;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * Probe extraction with Apache POI — what the library actually hands you.
 * Canonical pipe output: probe|coord|type|value
 * Args: [dataformatter] — with "dataformatter" values render through DataFormatter.
 */
public class ParseExcel {

    static final String[][] PROBES = {
        {"plain_text", "B2"}, {"unicode", "B3"}, {"integer", "B4"}, {"float", "B5"},
        {"date", "B6"}, {"datetime", "B7"}, {"leading_zero", "B8"},
        {"bool_true", "B9"}, {"bool_false", "B10"},
        {"formula_cached", "B11"}, {"formula_nocache", "B12"},
        {"empty_cell", "B13"}, {"merged_value", "B14"}, {"merged_absorbed", "C14"},
        {"empty_string", "B15"},
    };

    static final String[][] EPOCH_PROBES = {
        {"date1904_epoch", "B2"}, {"integer", "B3"},
    };

    static int colIndex(String coord) {
        return coord.charAt(0) - 'A';
    }

    static int rowIndex(String coord) {
        return Integer.parseInt(coord.substring(1)) - 1;
    }

    static String describe(Cell cell, DataFormatter formatter) {
        if (cell == null) {
            return "null-cell|<java null>";
        }
        CellType type = cell.getCellType();
        StringBuilder out = new StringBuilder();
        out.append(type.name()).append('|');
        if (formatter != null) {
            out.append('"').append(formatter.formatCellValue(cell)).append('"');
            return out.toString();
        }
        switch (type) {
            case NUMERIC:
                boolean isDate = DateUtil.isCellDateFormatted(cell);
                out.append("numeric ").append(cell.getNumericCellValue());
                if (isDate) {
                    out.append(" date-formatted");
                }
                break;
            case STRING:
                out.append('"').append(cell.getStringCellValue()).append('"');
                break;
            case BOOLEAN:
                out.append(cell.getBooleanCellValue());
                break;
            case FORMULA:
                CellType cached = cell.getCachedFormulaResultType();
                if (cached == CellType.NUMERIC) {
                    out.append("formula cached-numeric ").append(cell.getNumericCellValue());
                } else if (cached == CellType.STRING) {
                    out.append("formula cached-string \"").append(cell.getStringCellValue()).append('"');
                } else {
                    out.append("formula cached-type=").append(cached.name());
                }
                break;
            case BLANK:
                out.append("<blank>");
                break;
            default:
                out.append('<').append(type.name()).append('>');
        }
        return out.toString();
    }

    static void probe(Path file, String[][] probes, DataFormatter formatter) throws Exception {
        try (Workbook wb = new XSSFWorkbook(new FileInputStream(file.toFile()))) {
            Sheet sheet = wb.getSheetAt(0);
            for (String[] probe : probes) {
                Row row = sheet.getRow(rowIndex(probe[1]));
                Cell cell = row == null ? null : row.getCell(colIndex(probe[1]));
                System.out.println(probe[0] + "|" + probe[1] + "|" + describe(cell, formatter));
            }
        }
    }

    public static void main(String[] args) throws Exception {
        System.setOut(new java.io.PrintStream(
            new java.io.FileOutputStream(java.io.FileDescriptor.out), true, java.nio.charset.StandardCharsets.UTF_8));
        boolean useFormatter = args.length > 0 && args[0].equals("dataformatter");
        DataFormatter formatter = useFormatter ? new DataFormatter() : null;
        Path results = Paths.get(System.getProperty("user.dir")).resolve("results");
        System.out.println("# poi dataformatter=" + useFormatter);
        probe(results.resolve("fixture.xlsx"), PROBES, formatter);
        System.out.println("# fixture-1904.xlsx");
        probe(results.resolve("fixture-1904.xlsx"), EPOCH_PROBES, formatter);
    }
}
