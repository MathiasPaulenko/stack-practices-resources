import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;

import java.io.File;
import java.io.IOException;

/**
 * Copy-paste starter: extract text from a PDF with Apache PDFBox.
 *
 * <p>PDFBox is the tolerant reader of the corpus benchmark: it recovered the
 * truncated file most libraries refuse to open, and it was the only library
 * in any language that extracted correct text from the broken-encoding
 * fixture. Run from the java/ directory with: mvn -q compile exec:java
 * -Dexec.mainClass=ExtractText -Dexec.args="../corpus/simple-text.pdf"
 */
public class ExtractText {

    public static String extractText(File file, String password) throws IOException {
        try (PDDocument doc = password == null
                ? Loader.loadPDF(file)
                : Loader.loadPDF(file, password)) {
            String text = new PDFTextStripper().getText(doc);
            if (text.isBlank()) {
                throw new IOException(
                        "No text layer found - the PDF is probably a scan; run OCR first");
            }
            return text;
        }
    }

    public static void main(String[] args) throws IOException {
        File target = new File(args.length > 0 ? args[0] : "../corpus/simple-text.pdf");
        System.out.println(extractText(target, null));
    }
}
