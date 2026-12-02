// 容器內擷取 Xvfb 畫面（DISPLAY=:1），不需對外開放 VNC。用法：java Shot.java <out.png> [延遲秒] [張數] [間隔秒]
import java.awt.*; import java.awt.image.*; import javax.imageio.ImageIO; import java.io.File;
public class Shot { public static void main(String[] a) throws Exception {
  double delay = a.length > 1 ? Double.parseDouble(a[1]) : 0; int n = a.length > 2 ? Integer.parseInt(a[2]) : 1; double gap = a.length > 3 ? Double.parseDouble(a[3]) : 1;
  Thread.sleep((long) (delay * 1000)); Robot r = new Robot(); Rectangle s = new Rectangle(Toolkit.getDefaultToolkit().getScreenSize());
  for (int i = 0; i < n; i++) { BufferedImage img = r.createScreenCapture(s); ImageIO.write(img, "png", new File(a[0].replace(".png", "_" + i + ".png"))); Thread.sleep((long) (gap * 1000)); }
}}
