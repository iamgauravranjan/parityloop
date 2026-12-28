import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of RDMATURE, written by hand. Used by tests and the offline fake. */
public class Ported {
    private static final MathContext MC = CobolDecimal.INTERMEDIATE_CONTEXT;

    private static BigDecimal d(long value) {
        return BigDecimal.valueOf(value);
    }

    public static void main(String[] args) throws IOException {
        for (String r : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            BigDecimal instalment = CobolDecimal.parseDisplay(r.substring(7, 14), 7, 2);
            BigDecimal rate = CobolDecimal.parseDisplay(r.substring(14, 18), 4, 2);
            int months = Integer.parseInt(r.substring(18, 21));
            BigDecimal balance = d(0);
            BigDecimal deposited = d(0);
            BigDecimal interest = d(0);
            int quarter = 0;
            for (int month = 0; month < months; month++) {
                balance = CobolDecimal.compute(balance.add(instalment), 2, false, 9, false);
                deposited = CobolDecimal.compute(deposited.add(instalment), 2, false, 9, false);
                quarter++;
                if (quarter == 3) {
                    BigDecimal earned = CobolDecimal.compute(balance.multiply(rate).divide(d(400), MC), 2, true, 7, false);
                    balance = CobolDecimal.compute(balance.add(earned), 2, false, 9, false);
                    interest = CobolDecimal.compute(interest.add(earned), 2, false, 9, false);
                    quarter = 0;
                }
            }
            if (quarter > 0) {  // broken quarter: simple interest, truncated
                BigDecimal earned = CobolDecimal.compute(
                    balance.multiply(rate).multiply(d(quarter)).divide(d(1200), MC), 2, false, 7, false);
                balance = CobolDecimal.compute(balance.add(earned), 2, false, 9, false);
                interest = CobolDecimal.compute(interest.add(earned), 2, false, 9, false);
            }
            System.out.println("RD=" + r.substring(0, 7)
                + ";DEPOSITED=" + CobolDecimal.formatEdited(deposited, "Z(8)9.99")
                + ";INTEREST=" + CobolDecimal.formatEdited(interest, "Z(8)9.99")
                + ";MATURITY=" + CobolDecimal.formatEdited(balance, "Z(8)9.99"));
        }
    }
}
