import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class SafeJava {
    public static ResultSet getUser(Connection conn, String name) throws Exception {
        PreparedStatement ps = conn.prepareStatement("SELECT id, name FROM users WHERE name = ?");
        ps.setString(1, name);
        return ps.executeQuery();
    }
}

