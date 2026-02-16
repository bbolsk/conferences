#########################################################################
## Company : CloudQuant LLC https://www.CloudQuant.com
## report bugs, or ask questions at customer_success@cloudquant.com
## Copyright(c) 2020 All rights reserved
#########################################################################
## This source code is distributed under the MIT License.
##
## Provided for Informational Purposes Only
## MIT License
## Permission is hereby granted, free of charge, to any person obtaining a copy
## of this software and associated documentation files (the "Software"), to deal
## in the Software without restriction, including without limitation the rights
## to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
## copies of the Software, and to permit persons to whom the Software is furnished
## to do so, subject to the following conditions:
##
## The copyright notice and this permission notice shall be included in all copies
## or substantial portions of the Software.
## THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
## INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
## PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
## HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
## OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
## SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
###########################################################################

import os
import io
import sys
import ssl
import json
import zlib
import types
import base64
import pickle
import builtins
import requests
try:
    import httpx
    have_httpx=True
except:
    have_httpx=False
import tempfile
import contextlib
import pandas as pd
import pyarrow as pa
import OpenSSL.crypto
import socket
import urllib
from six import reraise
from collections import namedtuple
import pytz
from datetime import datetime
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12

_arginfo=namedtuple('_arginfo','name default desc1 descN')

url='https://api.cloudquant.ai'
pfx='liberator.pfx'
auth='liberator.json'

# from a gist
@contextlib.contextmanager
def _pfx_to_pem(pfx_path, pfx_password):
    try:
        ''' Decrypts the .pfx file to be used with requests. '''
        with open(pfx_path, 'rb') as pfx_file:
            pfx_data = pfx_file.read()
    except FileNotFoundError:
            raise Exception('PFX file not found.  Please make sure the liberator.pfx file is in your working directory, or set liberator.pfx=\'/path/to/liberator.pfx\'')
    # Extract the private key, certificate, and additional certificates from the PFX file
    private_key, certificate, additional_certificates = pkcs12.load_key_and_certificates(
        pfx_data, pfx_password.encode('utf-8')
    )
    # Use 'wb' mode for binary writing and ensure automatic cleanup by omitting 'delete=False'
    try:
        temp_name = None
        with tempfile.NamedTemporaryFile('wb', suffix='.pem', delete=False) as t_pem:
            # Write the private key, certificate, and any additional certificates as bytes
            if private_key:
                t_pem.write(private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))

            if certificate:
                t_pem.write(certificate.public_bytes(serialization.Encoding.PEM))

            if additional_certificates:
                for additional_certificate in additional_certificates:
                    t_pem.write(additional_certificate.public_bytes(serialization.Encoding.PEM))

            t_pem.flush()  # Ensure all data is written before yielding the file name

            # The 'delete=True' parameter in NamedTemporaryFile ensures the file is deleted on close
            # So, there's no need for manual deletion unless you set 'delete=False'
            temp_name = t_pem.name
            # print(t_pem.name)
            yield t_pem.name
    finally:
        if temp_name and os.path.exists(temp_name):
                os.remove(temp_name)

def _generator(r,compressed_transfer,debug_stream, warning_stream):
    args={}
    note_printed_or_na=True
    if not have_httpx:
        args['chunk_size']=4096
        note_printed_or_na=False
    for line in r.iter_lines(**args):
        # Show progress
        #print('.',end='')
        #sys.stdout.flush()
        # The response stream contains informational messages other than "batch"
        if line[0:14] == b'{"exception":"':
            msg=json.loads(''.join([chr(c) for c in line])) #, encoding='latin-1')
            del msg['exception'] # can't propagate w/o server code
            raise Exception(json.dumps(msg,indent=4))

        if line[0:10] != b'{"batch":"':
            if line[0:8] == b'{"log":"' and debug_stream:
                if not note_printed_or_na and warning_stream:
                    print('NOTE: installing httpx will provide lower latency warning/debug streams',file=warning_stream)
                    note_printed_or_na=True
                msg=json.loads(''.join([chr(c) for c in line]).rstrip(', \r\n')) #, encoding='latin-1')
                print(msg['log'],end='',file=debug_stream)
            elif line[0:12] == b'{"warning":"' and warning_stream:
                if not note_printed_or_na:
                    print('NOTE: installing httpx will provide lower latency warning/debug streams',file=warning_stream)
                    note_printed_or_na=True
                msg=json.loads(''.join([chr(c) for c in line]).rstrip(', \r\n')) #, encoding='latin-1')
                print(msg['warning'],end='',file=warning_stream)
            continue

        # cut out the payload from the JSON line w/o json module overhead
        decoded=base64.b64decode(line[10:-3]) # "},
        # interpret the payload as an Apache Arrow IPC stream
        reader=pa.ipc.open_stream(zlib.decompress(decoded) if compressed_transfer else decoded)
        # accumulate RecordBatch objects in a list
        for batch in reader:
            yield batch
    r.close()

def _datetime_serializer(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError("Type not serializable")

def _doit(url,data):
    args = {k:v for k,v in data.items() if k!='warning_stream'}
    if 'debug_stream' in args:
        args['debug_stream'] = False if args['debug_stream'] == None else True
    _json=json.dumps(args, default=_datetime_serializer)
    with _pfx_to_pem(pfx, '') as cert:
        if have_httpx:
            class IterRawLines:
                def __init__(self, client, req, resp):
                    self.resp=resp
                    # hold onto these b/c resp doesn't
                    self.client=client
                    self.req=req
                def close(self):
                    self.resp.close()
                def read(self):
                    return self.resp.read()
                def json(self):
                    return self.resp.json()
                def raise_for_status(self):
                    self.resp.raise_for_status()
                def iter_lines(self):
                    chunks=[]
                    for chunk in self.resp.iter_raw():
                        idx=0
                        l=len(chunk)
                        while idx<l:
                            nl=chunk[idx:].find(b'\n')
                            if nl == -1:
                                chunks.append(chunk[idx:])
                                break
                            chunks.append(chunk[idx:idx+nl+1])
                            yield b''.join(chunks)
                            chunks=[]
                            idx=idx+nl+1

            timeout=httpx.Timeout(None, connect=30) # disable other than connect
            client=httpx.Client(cert=cert, timeout=timeout, follow_redirects=True)
            req=client.build_request('POST', url, data=_json,
                    headers={'Content-Type':'application/json'}
                    )
            r=client.send(req,stream=True)
            r=IterRawLines(client,req,r)
        else:
            r=requests.post(url, data=_json,
                    headers={'Content-Type':'application/json'},
                    cert=cert,
                    stream=True)
        r.raise_for_status()
        if 'json_xfer' in data and not data['json_xfer']:
            # arrow
            return _generator(r,data['compress'],data['debug_stream'], data['warning_stream'])
        elif 'stats' in data and data['stats']:
            # TODO: streaming/debug_stream
            if have_httpx:
                r.read()
                r.close()
            return r.json()[-1]
        else:
            # json
            if have_httpx:
                r.read()
                r.close()
            return r.json()

def _dictify(l):
    return {t.name:t.default for t in l}

def _doc(purpose,args):
    f=io.StringIO()
    def print(*args, **kw):
        if 'file' in kw:
            del kw['file']
        vars(builtins)['print'](*args, file=f, **kw)

    print(purpose)
    print('')
    print('Keyword arguments:')
    for t in args:
        if t.name=='token':
            defval='<elided>'
        else:
            defval=t.default
        print(f'{t.name} -- {t.desc1} (default {defval})')
        for line in t.descN:
            print(f'\t{line}')
    print('... -- as instructed by your support representative')
    return f.getvalue()

_datasets_defaults = [
    _arginfo('details',False,'Include details about each dataset',[]),
    _arginfo('schema',False,'Include schema of each dataset',[]),
    _arginfo('user', os.getenv('LIBERATOR_USER',
            json.load(open(auth) if os.path.isfile(auth) else io.StringIO('{"user":null}'))['user']),
            'an authorized user', []),
    _arginfo('token', os.getenv('LIBERATOR_TOKEN',
            json.load(open(auth) if os.path.isfile(auth) else io.StringIO('{"token":null}'))['token']),
            'must match user', []),
    _arginfo('entitled', False, 'Only show entitled datasets', [])
]

def datasets(**_keyword):
    args=_dictify(_datasets_defaults)
    args.update(_keyword)
    args.update({'system':'API'})
    _url = args.pop('url', url)
    return _doit(f'{_url}/liberator/datasets',args)

_query_defaults = [
    _arginfo('name', None,'Dataset name', []),
    _arginfo('symbols', None,'Limit data to given symbol or list of symbols', []),

    _arginfo('as_of', None,'End of time range', ['YYYY-MM-DD [HH:MM:SS]','or microseconds UTC since epoch','or None means now']),
    _arginfo('back_to', None, 'Beginning of time range', ['None means last row only per symbol']),

    _arginfo('fields', None,'an optional filter of field names', ['(note: cannot remove mandatory fields)']),

    _arginfo('stats', None,"set to 'total' to get count per symbol", []),

    _arginfo('crux_key', None,'if querying for a Crux data set', []),

    _arginfo('user', os.getenv('LIBERATOR_USER',
            json.load(open(auth) if os.path.isfile(auth) else io.StringIO('{"user":null}'))['user']),
            'an authorized user', []),
    _arginfo('token', os.getenv('LIBERATOR_TOKEN',
            json.load(open(auth) if os.path.isfile(auth) else io.StringIO('{"token":null}'))['token']),
            'must match user', []),

    _arginfo('debug_stream', None,'send log info to this stream', ['e.g. sys.stderr']),

    _arginfo('warning_stream', sys.stderr,'send warning info to this stream', ['e.g. sys.stderr']),

    _arginfo('compress', True,'compress data during transfer', []),

    _arginfo('record_limit', None, 'Limit number of records', [])

]

def _convert_to_nytz(dt_obj):
    tz = pytz.timezone('America/New_York')
    if dt_obj.tzinfo is None or dt_obj.tzinfo.utcoffset(dt_obj) is None:
        dt_obj = tz.localize(dt_obj)
    else:
        dt_obj = dt_obj.astimezone(tz)
    return dt_obj

def query(**_keyword):
    args=_dictify(_query_defaults)
    args.update(_keyword)
    if args['user'] == None:
        raise Exception('No user arg provided. Please make sure the liberator.json file is in your working directory, or set liberator.auth=\'/path/to/liberator.json\'.  You can also provide the user arg to liberator.query.')
    if args['token'] == None:
        raise Exception('No token arg provided. Please make sure the liberator.json file is in your working directory, or set liberator.auth=\'/path/to/liberator.json\'.  You can also provide the token arg to liberator.query.')
    args.update({'system':'API', 'json_xfer':True if args['stats'] else False})
    for key in ['as_of', 'back_to']:
        if key in args and isinstance(args[key], datetime):
            args[key] = _convert_to_nytz(args[key])
    _url = args.pop('url', url)
    return _doit(f'{_url}/liberator/query',args)

_set_default_defaults = [
    _arginfo('function',None,'Name of the function',[]),
    _arginfo('arg',None,'Name of the argument',[]),
    _arginfo('value',None,'New default value of the argument',[]),
    _arginfo('desc1','','Description of field, iff new',[]),
    _arginfo('descN',[],'list other desc lines, if any',[]),
]

def set_default(**_keyword):
    args=_dictify(_set_default_defaults)
    args.update(_keyword)
    function=args['function']
    arg=args['arg']
    value=args['value']
    desc1=args['desc1']
    descN=args['descN']

    _d=None
    if function=='datasets':
        _d=_datasets_defaults
    elif function=='query':
        _d=_query_defaults
    elif function=='set_default':
        _d=_set_default_defaults

    if _d:
        found=False
        for i in range(len(_d)):
            if _d[i].name==arg:
                _d[i] = _d[i]._replace(default=value)
                found=True
        if not found:
            _d.append(_arginfo(arg,value,desc1,descN))
    
    datasets.__doc__=_doc('Get list of datasets',_datasets_defaults)
    query.__doc__=_doc('Stream data as generator of pyarrow RecordBatch',_query_defaults)
    set_default.__doc__=_doc('Override a function default',_set_default_defaults)

def get_dataframe(res, filedate_list=None, muts_order_batches=True):
    """Return query result as pandas dataframe

    Arguments:
    res -- the query generator
    filedata_list -- extract metadata date to this list, if applicable
    muts_order_batches -- time order (default True)
    """
    if isinstance(res,types.GeneratorType):
        batches = []
        for batch in res:
            if filedate_list is not None and batch.schema.metadata is not None and b'date' in batch.schema.metadata and batch.schema.metadata[b'date'] not in filedate_list:
                filedate_list.append(batch.schema.metadata[b'date'])
            batches.append(batch)
        tab=pa.Table.from_batches(batches)
        df=tab.to_pandas()
        if muts_order_batches:
            if 'muts' in df and '_seq' in df:
                df = df.sort_values(['muts', '_seq'])
            df.reset_index(drop=True,inplace=True)
        return df
    return pd.DataFrame(res)

def ping(url,timeout=1):
    message='success'
    host=''
    ip=''
    port=-1
    with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        try:
            parsed_url=urllib.parse.urlparse(url)
            host=parsed_url.hostname
            ip=socket.gethostbyname(host)
            port=socket.getservbyname(parsed_url.scheme) if not parsed_url.port else parsed_url.port
            s.settimeout(timeout)
            s.connect((host,port))
        except Exception as e:
            message=repr(e)
    return (host,ip,port,message)

# set default defaults
set_default()




# import charting to allow importing charting module through liberator
# 'from liberator import charting' is now available
# do not create dependency internally in liberator.py
try:
    import cloudquantcharting as charting
except ModuleNotFoundError:
    pass # running standalone



