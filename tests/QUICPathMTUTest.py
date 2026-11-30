#!/usr/bin/env python
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: Apache-2.0
#
# FastFileLink CLI - Fast, no-fuss file sharing
# Copyright (C) 2025-2026 FastFileLink contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import unittest
from unittest import mock

from QUICFlowControlTest import PatternPayload
from QUICTransferHarness import QUICTransferSession

MIB = 1024 * 1024


class DropCountObserver:
    """Keeps how many datagrams each side dropped because the interface refused them."""

    def __init__(self):
        self.serverDrops = None

    def onServerComplete(self, stream):
        self.serverDrops = stream.session.tooLargeSendDrops

    def onClientComplete(self, stream):
        pass


class QUICPathMTUTest(unittest.TestCase):
    """A datagram larger than the interface accepts is refused by the kernel (EMSGSIZE, libjuice -6).

    ngtcp2 path MTU discovery may probe with a datagram larger than the local interface accepts: uranus.nuwainfo.com
    has an MTU of 1472, so at most 1424 bytes of UDP payload over IPv6.  Such a probe is a lost packet for QUIC, not
    an error of the connection; the transfer used to die with "libjuice QUIC aggregate send failed: -6".

    FFL_P2P_UDP_MAX_DATAGRAM_BYTES injects the EMSGSIZE result of such an interface into the native send path; it does
    not change the MTU of the host.  The harness checks every received byte and the total length.
    """

    def testTransferSurvivesDatagramsTheInterfaceRefuses(self):
        for batch in (True, False):
            with self.subTest(batch=batch):
                environment = {'FFL_P2P_UDP_MAX_DATAGRAM_BYTES': '1300'}
                if not batch:
                    environment['FFL_P2P_QUIC_DISABLE_BATCH'] = '1'
                observer = DropCountObserver()

                with mock.patch.dict(os.environ, environment):
                    session = QUICTransferSession(
                        PatternPayload(32 * MIB), offset=0, timeout=60, chunkSize=256 * 1024, observer=observer
                    )
                    result = session.run()

                self.assertTrue(result.requestResult['cleanClose'])
                # Otherwise the transfer proves nothing: no datagram was refused.
                self.assertGreater(observer.serverDrops, 0)


if __name__ == '__main__':
    unittest.main()
