import com.unboundid.ldap.listener.*;
import java.net.*;
class Directory {
    public static void main(String[] args) throws Exception {
        var config = new InMemoryDirectoryServerConfig("dc=store,dc=test");
        config.setListenerConfigs(InMemoryListenerConfig.createLDAPConfig(
            "local", InetAddress.getByName("127.0.0.1"), 0, null));
        var ldap = new InMemoryDirectoryServer(config);
        ldap.startListening();
        ldap.add("dn: dc=store,dc=test", "objectClass: domain", "dc: store");
        ldap.add("dn: uid=reader,dc=store,dc=test", "objectClass: inetOrgPerson",
            "uid: reader", "cn: Alice", "sn: Example", "mail: reader@example.org",
            "userPassword: " + System.getenv("SO_CI_LDAP_PASSWORD"));
        System.out.println(ldap.getListenPort());
        System.in.read();
        ldap.shutDown(true);
    }
}
