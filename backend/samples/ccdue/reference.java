import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of CCMINDUE, written by hand. Used by tests and the offline fake. */
public class Ported {
    private static final MathContext MC = CobolDecimal.INTERMEDIATE_CONTEXT;

    private static BigDecimal d(long value) {
        return BigDecimal.valueOf(value);
    }

    private static BigDecimal percent(BigDecimal value, long rate, int intDigits) {
        return CobolDecimal.compute(value.multiply(d(rate)).divide(d(100), MC), 2, true, intDigits, false);
    }

    public static void main(String[] args) throws IOException {
        for (String r : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            BigDecimal outstanding = CobolDecimal.parseDisplay(r.substring(7, 17), 9, 2, true);  // SIGN LEADING SEPARATE
            BigDecimal paid = CobolDecimal.parseDisplay(r.substring(17, 26), 9, 2);
            int daysLate = Integer.parseInt(r.substring(26, 29));
            BigDecimal minDue = d(0);
            BigDecimal fee = d(0);
            BigDecimal gst = d(0);
            if (outstanding.signum() > 0) {
                minDue = percent(outstanding, 5, 7).max(d(200)).min(outstanding);
                if (daysLate > 0 && paid.compareTo(minDue) < 0) {
                    if (outstanding.compareTo(d(500)) <= 0) fee = d(0);
                    else if (outstanding.compareTo(d(5000)) <= 0) fee = d(500);
                    else if (outstanding.compareTo(d(10000)) <= 0) fee = d(750);
                    else if (outstanding.compareTo(d(25000)) <= 0) fee = d(950);
                    else fee = d(1100);
                    gst = percent(fee, 18, 4);
                }
            }
            System.out.println("CARD=" + r.substring(0, 7)
                + ";MIN-DUE=" + CobolDecimal.formatEdited(minDue, "Z(6)9.99")
                + ";LATE-FEE=" + CobolDecimal.formatEdited(fee, "Z(3)9.99")
                + ";GST=" + CobolDecimal.formatEdited(gst, "Z(3)9.99"));
        }
    }
}
