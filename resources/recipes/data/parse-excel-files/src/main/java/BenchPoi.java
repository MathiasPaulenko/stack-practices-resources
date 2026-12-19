import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.eventusermodel.XSSFReader;
import org.apache.poi.xssf.eventusermodel.XSSFSheetXMLHandler;
import org.apache.poi.xssf.model.SharedStrings;
import org.apache.poi.xssf.model.StylesTable;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.apache.poi.openxml4j.opc.OPCPackage;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;

import javax.xml.parsers.SAXParserFactory;
import java.io.File;
import java.io.InputStream;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * One benchmark operation per invocation, Java side.
 * Args: <poi-full|poi-sax> [file]
 * Prints: rows=<n> checksum=<value>
 */
public class BenchPoi {

    // Positional checksum mirrored across languages: numeric columns
    // id/amount/ratio/seq (0-based 0,2,5,7) summed + length of name (col 1).
    static double checksumRow(String[] values) {
        double total = 0;
        for (int col : new int[]{0, 2, 5, 7}) {
            if (col < values.length && values[col] != null) {
                try {
                    total += Double.parseDouble(values[col]);
                } catch (NumberFormatException ignored) {
                    // headers and non-numeric content contribute nothing
                }
            }
        }
        if (values.length > 1 && values[1] != null && values[1].length() < 1000) {
            // count string length only when it is not numeric-looking
            try {
                Double.parseDouble(values[1]);
            } catch (NumberFormatException e) {
                total += values[1].length();
            }
        }
        return total;
    }

    static void full(Path file) throws Exception {
        long rows = 0;
        double total = 0;
        try (Workbook wb = new XSSFWorkbook(new File(file.toString()))) {
            Sheet sheet = wb.getSheetAt(0);
            for (Row row : sheet) {
                rows++;
                String[] values = new String[8];
                for (int c = 0; c < 8; c++) {
                    Cell cell = row.getCell(c);
                    if (cell == null) continue;
                    switch (cell.getCellType()) {
                        case NUMERIC -> values[c] = Double.toString(cell.getNumericCellValue());
                        case STRING -> values[c] = cell.getStringCellValue();
                        case BOOLEAN -> values[c] = null;
                        default -> values[c] = null;
                    }
                }
                total += checksumRow(values);
            }
        }
        System.out.printf(java.util.Locale.ROOT, "rows=%d checksum=%.2f%n", rows, total);
    }

    /** SAX-style streaming read: rows are events, the workbook never materializes. */
    static void sax(Path file) throws Exception {
        long[] rows = {0};
        double[] total = {0};
        try (OPCPackage pkg = OPCPackage.open(file.toFile())) {
            XSSFReader reader = new XSSFReader(pkg);
            SharedStrings strings = reader.getSharedStringsTable();
            StylesTable styles = reader.getStylesTable();

            XSSFSheetXMLHandler.SheetContentsHandler contents = new XSSFSheetXMLHandler.SheetContentsHandler() {
                private String[] current;
                private int currentRow = -1;

                @Override
                public void startRow(int rowNum) {
                    current = new String[8];
                    currentRow = rowNum;
                }

                @Override
                public void endRow(int rowNum) {
                    rows[0]++;
                    total[0] += checksumRow(current);
                }

                @Override
                public void cell(String cellReference, String formattedValue, org.apache.poi.xssf.usermodel.XSSFComment comment) {
                    if (formattedValue == null || current == null) return;
                    int col = cellReference.charAt(0) - 'A';
                    if (col >= 0 && col < 8) {
                        current[col] = formattedValue;
                    }
                }
            };

            XMLReader parser = org.apache.poi.util.XMLHelper.newXMLReader();
            parser.setContentHandler(new XSSFSheetXMLHandler(styles, strings, contents, null, false));
            try (InputStream sheetStream = reader.getSheetsData().next()) {
                parser.parse(new InputSource(sheetStream));
            }
        }
        System.out.printf(java.util.Locale.ROOT, "rows=%d checksum=%.2f%n", rows[0], total[0]);
    }

    public static void main(String[] args) throws Exception {
        System.setOut(new java.io.PrintStream(
            new java.io.FileOutputStream(java.io.FileDescriptor.out), true, java.nio.charset.StandardCharsets.UTF_8));
        Path file = args.length > 1
            ? Paths.get(args[1])
            : Paths.get(System.getProperty("user.dir")).resolve("results").resolve("big.xlsx");
        switch (args[0]) {
            case "poi-full" -> full(file);
            case "poi-sax" -> sax(file);
            default -> throw new IllegalArgumentException("unknown op " + args[0]);
        }
    }
}
