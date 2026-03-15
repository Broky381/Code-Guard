public class ProcessRunner {
    public static void safeRun() throws Exception {
        new ProcessBuilder("cmd", "/c", "echo", "ok").start();
    }

    public static void vulnRun(String userArg) throws Exception {
        // Vulnerable: command injection
        Runtime.getRuntime().exec("cmd /c " + userArg);
    }
}

