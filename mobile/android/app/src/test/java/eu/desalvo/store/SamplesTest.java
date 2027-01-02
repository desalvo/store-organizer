package eu.desalvo.store;

import java.io.*;
import org.junit.Test;
import static org.junit.Assert.*;

public class SamplesTest {
    @Test public void actualOfflineBundle() throws IOException {
        try(InputStream in=new FileInputStream("src/main/assets/StoreOffline.html")) {
            String html=Samples.read(in);
            assertTrue(html.contains("connect-src 'none'"));
            assertTrue(html.contains("Server Setup"));
            assertTrue(html.contains("Etichette 50 × 30 mm"));
            assertTrue(html.contains("USB-C-2M"));
            assertTrue(html.contains("window.boot"));
        }
    }
    @Test(expected=IOException.class) public void rejectTruncatedBundle() throws IOException {
        Samples.read(new ByteArrayInputStream(new byte[5]));
    }
}
