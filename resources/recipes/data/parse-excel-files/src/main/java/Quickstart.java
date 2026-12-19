import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.FileInputStream;

public class Quickstart {
    public static void main(String[] args) throws Exception {
        try (Workbook wb = new XSSFWorkbook(new FileInputStream("data.xlsx"))) {
            DataFormatter formatter = new DataFormatter();
            Sheet sheet = wb.getSheetAt(0);
            boolean first = true;
            for (Row row : sheet) {
                if (first) { first = false; continue; } // header
                StringBuilder line = new StringBuilder();
                for (Cell cell : row) {
                    line.append(formatter.formatCellValue(cell)).append("\t");
                }
                System.out.println(line.toString().trim());
            }
        }
    }
}
