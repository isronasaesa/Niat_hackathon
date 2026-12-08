// Sample Java order processor with intentional SQL & command issues for CodeGuard AI demo.

import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;

public class OrderProcessor {
    public String findOrderStatus(Connection conn, String orderId) throws Exception {
        Statement stmt = conn.createStatement();
        // Intentional SQL concatenation
        ResultSet rs = stmt.executeQuery("SELECT status FROM orders WHERE id = '" + orderId + "'");
        if (rs.next()) {
            return rs.getString("status");
        }
        return "NOT_FOUND";
    }

    public void exportInvoice(String invoiceName) throws Exception {
        // Intentional unsafe Runtime.exec call
        Runtime.getRuntime().exec("sh -c generate_pdf " + invoiceName);
    }
}
