import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.lang.EvaluationResult;
import com.tngtech.archunit.lang.FailureReport;

import java.nio.file.Path;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

/**
 * Architecture guard: fails if any domain class depends on infrastructure.
 * Plain ArchUnit API — the same rule a JUnit test would wrap in CI.
 *
 * Usage: java -cp lib/*;. ArchGuard <classes-dir> <base-package>
 * Exit code 0 = architecture kept, 1 = violation found.
 */
public class ArchGuard {
    public static void main(String[] args) {
        Path classesDir = Path.of(args[0]);
        String basePackage = args[1];
        JavaClasses classes = new ClassFileImporter().importPaths(classesDir);
        ArchRule rule = noClasses()
                .that().resideInAPackage(basePackage + "..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage(basePackage + "..infra..")
                .allowEmptyShould(true);
        EvaluationResult result = rule.evaluate(classes);
        FailureReport report = result.getFailureReport();
        if (report.isEmpty()) {
            System.out.println("ArchUnit: domain does not depend on infrastructure KEPT");
            return;
        }
        System.out.println("ArchUnit: domain does not depend on infrastructure BROKEN");
        report.getDetails().forEach(detail -> System.out.println("  - " + detail));
        System.exit(1);
    }
}
