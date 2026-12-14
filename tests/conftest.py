"""Keep even import-time schema initialization away from real case data."""
import os
import tempfile
os.environ['VIGIL_DATA']=tempfile.mkdtemp(prefix='vigilai-test-bootstrap-')
