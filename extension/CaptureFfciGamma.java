import com.sun.jdi.ArrayReference;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.DoubleValue;
import com.sun.jdi.StackFrame;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.event.ClassPrepareEvent;
import com.sun.jdi.event.VMDeathEvent;
import com.sun.jdi.event.VMDisconnectEvent;

import java.io.BufferedWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

/** Observe the unmodified, hash-pinned JAR in a single-CPU FFCI score replay. */
public class CaptureFfciGamma {
    private static final String TARGET = "edu.cmu.tetrad.search.test.QuadraticFormPValues";

    private static void record(StackFrame frame, BufferedWriter out) throws Exception {
        var locals = frame.getValues(frame.visibleVariables());
        double sum = 0, squares = 0;
        var eigenvalues = (ArrayReference) locals.get(frame.visibleVariableByName("eig"));
        for (var value : eigenvalues.getValues()) {
            double eigenvalue = ((DoubleValue) value).value();
            sum += eigenvalue;
            squares += eigenvalue * eigenvalue;
        }
        double mean = ((DoubleValue) locals.get(frame.visibleVariableByName("mu"))).value();
        double variance = ((DoubleValue) locals.get(frame.visibleVariableByName("var"))).value();
        if (mean != sum || variance != 2 * squares || !(mean > 0 && variance > 0)) {
            throw new IllegalStateException("Gamma moments disagree with the native eigenvalues");
        }
        out.write(locals.get(frame.visibleVariableByName("stat")) + "," + mean + "," + variance
                + "," + locals.get(frame.visibleVariableByName("k"))
                + "," + locals.get(frame.visibleVariableByName("theta")));
        out.newLine();
    }

    private static void capture(VirtualMachine vm, BufferedWriter out) throws Exception {
        var requests = vm.eventRequestManager();
        var prepare = requests.createClassPrepareRequest();
        prepare.addClassFilter(TARGET);
        prepare.enable();
        int count = 0;
        while (true) {
            var events = vm.eventQueue().remove();
            for (var event : events) {
                if (event instanceof ClassPrepareEvent ready) {
                    var method = ready.referenceType().methodsByName("gammaSatterthwaiteP", "(D[D)D").get(0);
                    // The pinned method has loaded k and theta immediately before line 99.
                    var location = method.locationsOfLine(99).get(0);
                    if (location.codeIndex() != 132) {
                        throw new IllegalStateException("Unexpected Gamma call site");
                    }
                    requests.createBreakpointRequest(location).enable();
                } else if (event instanceof BreakpointEvent hit) {
                    record(hit.thread().frame(0), out);
                    count++;
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    if (count == 0) throw new IllegalStateException("No FFCI Gamma calls observed");
                    return;
                }
            }
            events.resume();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) throw new IllegalArgumentException("Expected OUTPUT.csv COMMAND [ARG ...]");
        var connector = Bootstrap.virtualMachineManager().listeningConnectors().stream()
                .filter(c -> c.name().equals("com.sun.jdi.SocketListen")).findFirst().orElseThrow();
        var settings = connector.defaultArguments();
        settings.get("localAddress").setValue("127.0.0.1");
        settings.get("timeout").setValue("90000");
        var command = new ProcessBuilder(Arrays.copyOfRange(args, 1, args.length)).inheritIO();
        try (var out = Files.newBufferedWriter(Path.of(args[0]), StandardOpenOption.CREATE_NEW)) {
            out.write("statistic,mean,variance,shape,scale");
            out.newLine();
            String address = connector.startListening(settings);
            command.environment().put("JAVA_TOOL_OPTIONS",
                    "-agentlib:jdwp=transport=dt_socket,server=n,suspend=y,address=" + address);
            var child = command.start();
            try {
                VirtualMachine vm;
                try {
                    vm = connector.accept(settings);
                } finally {
                    connector.stopListening(settings);
                }
                capture(vm, out);
                if (child.waitFor() != 0) throw new IllegalStateException("Score replay failed");
            } finally {
                if (child.isAlive()) child.destroyForcibly();
            }
        }
    }
}
