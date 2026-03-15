// test_java_new_vulns.java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public class test_java_new_vulns {

    // Existing Vulnerability 1: hardcoded-password
    private static final String password = "java_new_secret_pass";

    // Existing Vulnerability 2: debug-print-java
    public static void main(String[] args) {
        System.out.println("Debugging Java code...");

        // New Vulnerability 3: runtime-exec
        try {
            Runtime.getRuntime().exec("ls -la");
        } catch (Exception e) {
            e.printStackTrace();
        }

        // New Vulnerability 4: sql-statement-concat
        String userId = "123";
        String query = "SELECT * FROM users WHERE id = " + userId + ";"; // SQL Injection

        // Existing Vulnerability 5: insecure-hash-md5
        try {
            MessageDigest md5Digest = MessageDigest.getInstance("MD5");
            md5Digest.update("data for md5".getBytes());
        } catch (NoSuchAlgorithmException e) {
            e.printStackTrace();
        }
    }
}
