import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of MINBAL, written by hand. Used by tests and the offline fake. */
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
            BigDecimal average = CobolDecimal.parseDisplay(r.substring(7, 16), 9, 2);
            char area = r.charAt(16);
            BigDecimal required = area == 'M' ? d(10000) : area == 'U' ? d(5000) : d(1000);
            BigDecimal cap = area == 'M' ? d(600) : area == 'U' ? d(300) : d(150);
            BigDecimal shortfall = d(0);
            BigDecimal fee = d(0);
            BigDecimal gst = d(0);
            if (average.compareTo(required) < 0) {
                shortfall = CobolDecimal.compute(required.subtract(average), 2, false, 5, false);
                fee = percent(shortfall, 6, 3).min(cap);
                gst = percent(fee, 18, 3);
            }
            System.out.println("ACCOUNT=" + r.substring(0, 7)
                + ";SHORTFALL=" + CobolDecimal.formatEdited(shortfall, "Z(4)9.99")
                + ";FEE=" + CobolDecimal.formatEdited(fee, "Z(2)9.99")
                + ";GST=" + CobolDecimal.formatEdited(gst, "Z(2)9.99"));
        }
    }
}
