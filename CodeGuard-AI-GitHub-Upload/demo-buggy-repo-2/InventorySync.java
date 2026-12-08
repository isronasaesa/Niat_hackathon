// Java inventory synchronization worker (contains intentional security & resource bugs for demo).

import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;

public class InventorySync {
    public int getAvailableStock(Connection conn, String sku) throws Exception {
        Statement stmt = conn.createStatement();
        // Security risk: SQL injection via string concatenation; Statement is never closed
        ResultSet rs = stmt.executeQuery("SELECT qty FROM inventory WHERE sku = '" + sku + "'");
        if (rs.next()) {
            return rs.getInt("qty");
        }
        return 0;
    }

    public int reserveStock(int currentStock, int requestedQty) {
        // Bug: allows negative stock when requestedQty > currentStock or requestedQty < 0
        return currentStock - requestedQty;
    }

    public void runCleanupHook(String warehouseCode) throws Exception {
        // Security risk: unsafe command execution
        Runtime.getRuntime().exec("sh -c cleanup_warehouse.sh " + warehouseCode);
    }
}
