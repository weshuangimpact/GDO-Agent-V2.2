// Operates the virtual Xvfb display (DISPLAY=:1) inside the URSim container; never touches the host desktop.
// Usage: java Ui click X Y | sleep S | shot out.png | shots prefix N gap
import java.awt.*; import java.awt.event.InputEvent; import java.awt.image.*; import javax.imageio.ImageIO; import java.io.File;
public class Ui { public static void main(String[] a) throws Exception {
  Robot r = new Robot(); Rectangle s = new Rectangle(Toolkit.getDefaultToolkit().getScreenSize());
  for (int i = 0; i < a.length; i++) {
    switch (a[i]) {
      case "click": r.mouseMove(Integer.parseInt(a[++i]), Integer.parseInt(a[++i])); r.delay(150); r.mousePress(InputEvent.BUTTON1_MASK); r.delay(80); r.mouseRelease(InputEvent.BUTTON1_MASK); r.delay(600); break;
      case "sleep": Thread.sleep((long) (Double.parseDouble(a[++i]) * 1000)); break;
      case "shot": ImageIO.write(r.createScreenCapture(s), "png", new File(a[++i])); break;
      case "shots": { String p = a[++i]; int n = Integer.parseInt(a[++i]); double g = Double.parseDouble(a[++i]);
        for (int k = 0; k < n; k++) { ImageIO.write(r.createScreenCapture(s), "png", new File(p + "_" + String.format("%02d", k) + ".png")); Thread.sleep((long) (g * 1000)); } break; }
    }
  }
}}
