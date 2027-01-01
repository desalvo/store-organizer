package eu.desalvo.store;

import org.junit.Test;
import static org.junit.Assert.*;

public class SamplesTest {
    private Samples fixture() { return new Samples("Cavo USB-C","Switch a 8 porte","Etichette"); }
    @Test public void searchWithinWarehouse() {
        Samples model=fixture();
        assertEquals(16,model.total(0,""));
        assertEquals(23,model.total(1,""));
        assertEquals(12,model.total(0,"usb-c-2m"));
        assertEquals(3,model.total(1,"USB-C-2M"));
        assertEquals(4,model.total(0,"porte"));
        assertEquals(20,model.total(1,"  c08 "));
        assertEquals(0,model.total(0,"L-201"));
        assertEquals(0,model.total(1,"unknown"));
    }
    @Test public void isolatedBoundedEditsAndReset() {
        Samples model=fixture();
        Samples.Lot lot=model.visible(1,"L-201").get(0);
        lot.adjust(1);
        assertEquals(24,model.total(1,""));
        assertEquals(16,model.total(0,""));
        assertEquals(23,fixture().total(1,""));
        for(int i=0;i<10;i++) lot.adjust(-1);
        assertEquals(0,lot.units());
        for(int i=0;i<1100;i++) lot.adjust(1);
        assertEquals(999,lot.units());
        model.reset();
        assertEquals(3,lot.units());
    }
}
