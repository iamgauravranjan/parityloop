import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class Ported {
    private static BigDecimal d(String value) {
        return CobolDecimal.D(value);
    }

    public static void main(String[] args) throws IOException {
        List<String> records = Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8);
        for (String r : records) {
            String loan = r.substring(0, 7);
            BigDecimal principal = CobolDecimal.parseDisplay(r.substring(7, 16), 9, 2);
            BigDecimal rate = CobolDecimal.parseDisplay(r.substring(16, 20), 4, 2);
            int months = Integer.parseInt(r.substring(20, 23).trim());
            if (months == 0) months = 1;

            BigDecimal emi;
            if (rate.signum() == 0) {
                emi = CobolDecimal.compute(principal.divide(BigDecimal.valueOf(months),
                    CobolDecimal.INTERMEDIATE_CONTEXT), 2, true, 7, false);
            } else {
                BigDecimal monthly = CobolDecimal.compute(rate.divide(d("1200"), CobolDecimal.INTERMEDIATE_CONTEXT),
                    8, false, 1, false);
                BigDecimal factor = BigDecimal.ONE;
                for (int i = 0; i < months; i++) {
                    factor = CobolDecimal.compute(factor.multiply(d("1").add(monthly),
                        CobolDecimal.INTERMEDIATE_CONTEXT), 8, false, 4, false);
                }
                emi = CobolDecimal.compute(principal.multiply(monthly, CobolDecimal.INTERMEDIATE_CONTEXT)
                    .multiply(factor, CobolDecimal.INTERMEDIATE_CONTEXT)
                    .divide(factor.subtract(BigDecimal.ONE), CobolDecimal.INTERMEDIATE_CONTEXT),
                    2, true, 7, false);
            }
            BigDecimal total = CobolDecimal.compute(emi.multiply(BigDecimal.valueOf(months),
                CobolDecimal.INTERMEDIATE_CONTEXT), 2, false, 9, false);
            BigDecimal interest = CobolDecimal.compute(total.subtract(principal), 2, false, 9, false);
            System.out.println("LOAN=" + loan
                + ";EMI=" + CobolDecimal.formatEdited(emi, "Z(6)9.99")
                + ";TOTAL=" + CobolDecimal.formatEdited(total, "Z(8)9.99")
                + ";INTEREST=" + CobolDecimal.formatEdited(interest, "-(9)9.99"));
        }
    }
}
