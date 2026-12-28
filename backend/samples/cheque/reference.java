import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of CHQBOUNCE, written by hand. Used by tests and the offline fake. */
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
            BigDecimal amount = CobolDecimal.parseDisplay(r.substring(7, 16), 9, 2);
            BigDecimal balance = CobolDecimal.parseDisplay(r.substring(16, 25), 9, 2);
            char reason = r.charAt(25);
            int returns = Integer.parseInt(r.substring(26, 28));
            BigDecimal penalty = d(0);
            if (reason == 'F') {
                // PIC 9(4)V99: a penalty of 10,000 or more loses its high digit before the cap
                penalty = CobolDecimal.compute(amount.multiply(d(25)).divide(d(10000), MC), 2, true, 4, false);
                penalty = penalty.max(d(350)).min(d(750));
                if (returns >= 2) penalty = penalty.add(d(250));  // the third return or later
            } else if (reason == 'S') {
                penalty = d(150);
            }
            BigDecimal gst = percent(penalty, 18, 4);
            BigDecimal newBalance = CobolDecimal.compute(balance.subtract(penalty).subtract(gst), 2, false, 7, false);
            System.out.println("CHEQUE=" + r.substring(0, 7)
                + ";PENALTY=" + CobolDecimal.formatEdited(penalty, "Z(3)9.99")
                + ";GST=" + CobolDecimal.formatEdited(gst, "Z(3)9.99")
                + ";BALANCE=" + CobolDecimal.formatEdited(newBalance, "-(7)9.99"));
        }
    }
}
