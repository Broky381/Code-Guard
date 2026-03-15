public class VulnJava {
    public static void run(String userArg) throws Exception {
        // Vulnerable: command execution from user input
        Runtime.getRuntime().exec("cmd /c " + userArg);
    }
}

