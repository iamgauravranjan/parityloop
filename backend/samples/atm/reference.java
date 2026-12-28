import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Reference port of ATMFEE, written by hand. Used by tests and the offline fake. */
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
            String account = r.substring(0, 7);
            BigDecimal balance = CobolDecimal.parseDisplay(r.substring(7, 16), 9, 2);
            BigDecimal amount = CobolDecimal.parseDisplay(r.substring(16, 23), 7, 2);
            int count = Integer.parseInt(r.substring(23, 25));
            int free = r.startsWith("YY", 25) ? 3 : 5;
            boolean declined = amount.compareTo(balance) > 0;
            BigDecimal fee = declined ? d(25) : count > free ? d(23) : d(0);
            BigDecimal gst = percent(fee, 18, 3);
            BigDecimal left = declined ? balance : balance.subtract(amount);
            BigDecimal newBalance = CobolDecimal.compute(left.subtract(fee).subtract(gst), 2, false, 7, false);
            System.out.println("ACCOUNT=" + account
                + ";STATUS=" + (declined ? "DECLINED" : "PAID    ")  // PIC X(8) keeps its trailing spaces
                + ";FEE=" + CobolDecimal.formatEdited(fee, "Z(2)9.99")
                + ";GST=" + CobolDecimal.formatEdited(gst, "Z(2)9.99")
                + ";BALANCE=" + CobolDecimal.formatEdited(newBalance, "-(7)9.99"));
        }
    }
}
