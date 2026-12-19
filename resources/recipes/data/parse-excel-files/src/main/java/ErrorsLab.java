import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.FileInputStream;
import java.nio.file.Path;
import java.nio.file.Paths;

/** Reproduce the real exceptions of the Apache POI ecosystem. */
public class ErrorsLab {

    static void show(String label, ThrowingRunnable fn) {
        System.out.println("--- " + label);
        try {
            fn.run();
            System.out.println("no error");
        } catch (Exception e) {
            String msg = e.getMessage();
            System.out.println(e.getClass().getName() + (msg == null ? "" : ": " + msg));
        }
    }

    interface ThrowingRunnable {
        void run() throws Exception;
    }

    public static void main(String[] args) {
        System.setOut(new java.io.PrintStream(
            new java.io.FileOutputStream(java.io.FileDescriptor.out), true, java.nio.charset.StandardCharsets.UTF_8));
        Path results = Paths.get(System.getProperty("user.dir")).resolve("results");
        System.out.println("=== poi " + org.apache.poi.Version.getVersion());

        show("missing file", () -> {
            new XSSFWorkbook(new FileInputStream(results.resolve("nope.xlsx").toFile())).close();
        });

        show("corrupt/renamed file", () -> {
            new XSSFWorkbook(new FileInputStream(results.resolve("corrupt.xlsx").toFile())).close();
        });

        show("wrong sheet name", () -> {
            try (Workbook wb = new XSSFWorkbook(new FileInputStream(results.resolve("fixture.xlsx").toFile()))) {
                Sheet sheet = wb.getSheet("Data");
                if (sheet == null) {
                    System.out.println("wb.getSheet(\"Data\") returns null — no exception, NPE downstream at first use");
                    sheet.getRow(0); // the NPE the user actually meets
                }
            }
        });
    }
}
