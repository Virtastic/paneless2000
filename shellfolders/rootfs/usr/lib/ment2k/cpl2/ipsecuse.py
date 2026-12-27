"""What the IPSec Settings window (ipsecset.Choice) means in the NetworkManager profile of an L2TP connection.  The preshared key goes into
NetworkManager's own storage."""
import netconns as nc

CERT_KEYS = ('machine-ca', 'machine-cert', 'machine-key')


def choice(c):
    """what the profile says now"""
    import ipsecset
    d = c.data if c.service == nc.L2TP else {}
    if d.get('machine-auth-type') == 'tls' and d.get('machine-cert'):
        return ipsecset.Choice('cert', 'the certificate selected before')
    return ipsecset.Choice('psk' if 'ipsec-psk-flags' in d else '')


def with_key(data, key):
    """the connection's data for a preshared key"""
    data = {k: v for k, v in data.items() if k not in CERT_KEYS and k != 'machine-auth-type'}
    data.update({'ipsec-enabled': 'yes', 'ipsec-psk-flags': str(nc.SYSTEM)})
    return data
