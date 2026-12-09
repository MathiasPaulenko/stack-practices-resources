import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVPrinter;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.streaming.SXSSFWorkbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.BufferedWriter;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

/**
 * Java export benchmark. Same SQLite fixture as the Python and Node runs.
 * Memory is measured externally by scripts/run_benchmarks.py.
 *
 * Modes:
 *   csv-stream   JDBC cursor + Commons CSV, one row at a time
 *   xssf-memory  XSSFWorkbook keeps every row object in memory
 *   sxssf-stream SXSSFWorkbook keeps a sliding window, flushes the rest to temp files
 *
 * Note the OutputStream handling: the stream sits inside the
 * try-with-resources, so it is closed before the workbook closes.
 * The old version of this example leaked it — on Windows that locks the
 * file until the JVM exits.
 */
public class ExportBench {

    private static final String[] COLUMNS = {
        "id", "name", "email", "company", "address", "balance", "created_at", "notes"
    };
    private static final String QUERY =
        "SELECT id, name, email, company, address, balance, created_at, notes FROM users ORDER BY id LIMIT ?";

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        String db = args[1];
        int rows = Integer.parseInt(args[2]);
        Path out = Path.of(args[3]);
        switch (mode) {
            case "csv-stream" -> exportCsvStream(db, rows, out);
            case "xssf-memory" -> exportXssfMemory(db, rows, out);
            case "sxssf-stream" -> exportSxssfStream(db, rows, out);
            default -> {
                System.err.println("unknown mode " + mode);
                System.exit(2);
            }
        }
        System.err.println("done " + mode);
    }

    private static Connection connect(String db) throws Exception {
        return DriverManager.getConnection("jdbc:sqlite:" + db);
    }

    static void exportCsvStream(String db, int rows, Path out) throws Exception {
        try (Connection conn = connect(db);
             PreparedStatement ps = conn.prepareStatement(QUERY)) {
            ps.setInt(1, rows);
            ps.setFetchSize(2000);
            try (ResultSet rs = ps.executeQuery();
                 BufferedWriter writer = Files.newBufferedWriter(out, StandardCharsets.UTF_8);
                 CSVPrinter printer = new CSVPrinter(writer,
                         CSVFormat.DEFAULT.builder().setHeader(COLUMNS).build())) {
                while (rs.next()) {
                    printer.printRecord(
                        rs.getLong(1), rs.getString(2), rs.getString(3), rs.getString(4),
                        rs.getString(5), rs.getDouble(6), rs.getString(7), rs.getString(8));
                }
            }
        }
    }

    static void exportXssfMemory(String db, int rows, Path out) throws Exception {
        try (Workbook workbook = new XSSFWorkbook();
             OutputStream fileOut = Files.newOutputStream(out)) {
            fillSheet(workbook.createSheet("users"), db, rows);
            workbook.write(fileOut);
        }
    }

    static void exportSxssfStream(String db, int rows, Path out) throws Exception {
        try (SXSSFWorkbook workbook = new SXSSFWorkbook(100);
             OutputStream fileOut = Files.newOutputStream(out)) {
            fillSheet(workbook.createSheet("users"), db, rows);
            workbook.write(fileOut);
            workbook.dispose();
        }
    }

    private static void fillSheet(Sheet sheet, String db, int rows) throws Exception {
        int rowNum = 0;
        Row header = sheet.createRow(rowNum++);
        for (int c = 0; c < COLUMNS.length; c++) {
            header.createCell(c).setCellValue(COLUMNS[c]);
        }
        try (Connection conn = connect(db);
             PreparedStatement ps = conn.prepareStatement(QUERY)) {
            ps.setInt(1, rows);
            ps.setFetchSize(2000);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Row row = sheet.createRow(rowNum++);
                    row.createCell(0).setCellValue(rs.getLong(1));
                    row.createCell(1).setCellValue(rs.getString(2));
                    row.createCell(2).setCellValue(rs.getString(3));
                    row.createCell(3).setCellValue(rs.getString(4));
                    row.createCell(4).setCellValue(rs.getString(5));
                    row.createCell(5).setCellValue(rs.getDouble(6));
                    row.createCell(6).setCellValue(rs.getString(7));
                    String notes = rs.getString(8);
                    if (notes != null) {
                        row.createCell(7).setCellValue(notes);
                    }
                }
            }
        }
    }
}
