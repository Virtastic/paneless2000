"""Finding 3: UDP 500 and 4500 are closed with the icon, whoever has sent a packet; only a VPN this computer has dialled keeps strongSwan"""
from lib import *
SA = 'list-sa event {%s {uniqueid=7 version=1 state=%s local-host=10.0.0.1 remote-host=203.0.113.9 child-sas {l2tp-1 {name=l2tp state=INSTALLED}}}}\n'


class T(Case):
    def deleted(self, sas, dials=False):
        self.fake_run()
        self.calls.clear()
        self.answers = {'swanctl --list-sas': (0, sas)}
        self.d.charon_pid, self.d.dialling = lambda: 4242, lambda: dials
        self.d.stop()
        return bool(self.ran('ipsec stop'))

    def test_all(self):
        for what, sas, dials, closes in (
                ('nobody', '', False, True), ('a stranger, half open', SA % ('(unnamed)', 'CONNECTING'), False, True),
                ('our own caller', SA % ('paneless-ras', 'ESTABLISHED'), False, True),
                ('both', SA % ('paneless-ras', 'ESTABLISHED') + SA % ('(unnamed)', 'CONNECTING'), False, True),
                ('a dialled VPN', SA % ('0f0e-uuid', 'ESTABLISHED'), False, False),
                ('a dialled VPN and a caller', SA % ('paneless-ras', 'ESTABLISHED') + SA % ('0f0e-uuid', 'ESTABLISHED'), False, False),
                ('a VPN being dialled', '', True, False)):
            self.assertEqual(self.deleted(sas, dials), closes, what)


if __name__ == '__main__':
    unittest.main()
