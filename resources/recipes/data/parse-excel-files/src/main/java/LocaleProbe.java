import org.apache.poi.ss.usermodel.*;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.FileInputStream;
import java.util.Locale;

/**
 * Evidence for the page's locale claim: DataFormatter follows the system
 * locale unless constructed with an explicit one. On the es-ES lab machine
 * the no-arg formatter renders 3,14 with a comma; Locale.ROOT and Locale.US
 * render 3.14. The raw numeric value never depends on locale.
 */
public class LocaleProbe {
    public static void main(String[] args) throws Exception {
        String path = args.length > 0 ? args[0] : "results/fixture.xlsx";
        try (Workbook wb = new XSSFWorkbook(new FileInputStream(path))) {
            Sheet sheet = wb.getSheetAt(0);
            Cell floatCell = null;
            for (Row row : sheet) {
                Cell a = row.getCell(0);
                if (a != null && "float".equals(a.getStringCellValue())) {
                    floatCell = row.getCell(1);
                    break;
                }
            }
            if (floatCell == null) {
                throw new IllegalStateException("fixture is missing the float probe row");
            }
            System.out.println("system locale: " + Locale.getDefault());
            System.out.println("new DataFormatter():        " + new DataFormatter().formatCellValue(floatCell));
            System.out.println("new DataFormatter(ROOT):    " + new DataFormatter(Locale.ROOT).formatCellValue(floatCell));
            System.out.println("new DataFormatter(US):      " + new DataFormatter(Locale.US).formatCellValue(floatCell));
            System.out.println("getNumericCellValue():      " + floatCell.getNumericCellValue());
        }
    }
}
