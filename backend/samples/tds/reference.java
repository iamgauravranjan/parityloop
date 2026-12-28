import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of TDSINT, written by hand. Used by tests and the offline fake. */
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
            BigDecimal deposit = CobolDecimal.parseDisplay(r.substring(7, 16), 9, 2);
            BigDecimal rate = CobolDecimal.parseDisplay(r.substring(16, 21), 5, 4);
            BigDecimal limit = r.charAt(21) == 'Y' ? d(12500) : d(10000);
            long taxRate = r.charAt(22) == 'Y' ? 10 : 20;
            BigDecimal interest = CobolDecimal.compute(deposit.multiply(rate).divide(d(4), MC), 2, true, 7, false);
            BigDecimal tds = d(0);
            if (interest.compareTo(limit) > 0) {
                // rounded twice: to the paisa, then to the rupee
                tds = CobolDecimal.compute(percent(interest, taxRate, 7), 0, true, 7, false);
            }
            BigDecimal net = CobolDecimal.compute(interest.subtract(tds), 2, false, 7, false);
            System.out.println("ACCOUNT=" + r.substring(0, 7)
                + ";INTEREST=" + CobolDecimal.formatEdited(interest, "Z(6)9.99")
                + ";TDS=" + CobolDecimal.formatEdited(tds, "Z(6)9")
                + ";NET=" + CobolDecimal.formatEdited(net, "Z(6)9.99"));
        }
    }
}
