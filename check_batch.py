#!/usr/bin/env python3
"""Check every CSV row against a QR-only PNG ZIP, without extracting or networking."""
import argparse,base64,csv,hashlib,io,json,os,re,signal,stat,struct,subprocess,sys,time,zipfile
from pathlib import Path

LIMITS={'max_rows':5000,'max_csv_bytes':8*1024*1024,'max_zip_bytes':128*1024*1024,'max_member_bytes':8*1024*1024,'max_total_bytes':256*1024*1024,'max_pixels':4000000,'deadline_seconds':120}
JS_SPACE='\u0009\u000a\u000b\u000c\u000d\u0020\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff'
def sha(b):return hashlib.sha256(b).hexdigest()
class CheckError(Exception):
 def __init__(self,code):self.code=code
def trim(s):return s.strip(JS_SPACE)
def clean_name(s):
 # Production sanitizes UTF-16 code units: an emoji becomes two underscores.
 units=s.encode('utf-16-le','surrogatepass');chars=''.join(chr(struct.unpack_from('<H',units,i)[0])for i in range(0,len(units),2))
 chars=''.join(c if c in JS_SPACE or re.fullmatch(r'[a-zA-Z0-9\u4e00-\u9fff_\-]',c)else'_' for c in chars)
 return re.sub('['+re.escape(JS_SPACE)+']+','_',chars)
def read_limited(path,limit,code):
 try:
  with open(path,'rb')as f:b=f.read(limit+1)
 except OSError:raise CheckError('input_unreadable')
 if len(b)>limit:raise CheckError(code)
 return b
def parse_csv(data,text_column,name_column):
 try:
  reader=csv.reader(io.StringIO(data.decode('utf-8-sig'),newline=''),strict=True);header=[trim(x)for x in next(reader)]
  if len(header)!=len(set(header)):raise CheckError('duplicate_csv_header')
  if text_column==name_column or text_column not in header or name_column not in header:raise CheckError('selected_column_missing_or_ambiguous')
  ti,ni=header.index(text_column),header.index(name_column);expected=[];skipped=0
  for record,row in enumerate(reader,2):
   if record>LIMITS['max_rows']*2+2:raise CheckError('csv_row_limit')
   if not row or not any(trim(x)for x in row):continue
   if len(row)!=len(header):raise CheckError('csv_column_count_mismatch')
   text,name=trim(row[ti]),trim(row[ni])
   if not text:skipped+=1;continue
   if not name:raise CheckError('blank_name_not_supported')
   n=len(expected)+1;filename=f'{n}_{clean_name(name)}_qr.png'
   if len(filename.encode('utf-8'))>65535:raise CheckError('filename_too_long')
   expected.append({'row':n,'source_record':record,'text':text,'name':name,'filename':filename})
   if n>LIMITS['max_rows']:raise CheckError('csv_row_limit')
  if not expected:raise CheckError('empty_csv_payload')
  return expected,skipped
 except CheckError:raise
 except (UnicodeError,csv.Error,StopIteration):raise CheckError('invalid_csv')
def no_network(event,args):
 if event in ['socket.connect','socket.connect_ex','socket.getaddrinfo']:raise CheckError('network_forbidden')
def inspect(a):
 result={'schema_version':1,'tool':'bulkqr-batch-check-v1','scope':'Local CSV / QR-only ZIP; not account entitlement, physical scan or independent adoption','pass':False,'errors':[],'rows':[],'limits':LIMITS,'values_included':a.include_values}
 decoder=None;start=time.monotonic()
 try:
  from PIL import Image,UnidentifiedImageError
  Image.MAX_IMAGE_PIXELS=LIMITS['max_pixels']
  csv_bytes=read_limited(a.csv,LIMITS['max_csv_bytes'],'csv_size_limit');zip_bytes=read_limited(a.zip,LIMITS['max_zip_bytes'],'zip_size_limit')
  result['input_sha256']={'csv':sha(csv_bytes),'zip':sha(zip_bytes)}
  expected,skipped=parse_csv(csv_bytes,a.text_column,a.name_column)
  result['summary']={'expected_rows':len(expected),'skipped_empty_text':skipped,'archive_files':0,'matched':0,'missing':0,'extra':0,'failed_rows':0}
  with zipfile.ZipFile(io.BytesIO(zip_bytes))as archive:
   infos=archive.infolist();names=[x.filename for x in infos]
   if len(infos)>LIMITS['max_rows']+100:raise CheckError('zip_member_count_limit')
   if len(names)!=len(set(names)):raise CheckError('duplicate_zip_member')
   if sum(x.file_size for x in infos)>LIMITS['max_total_bytes']:raise CheckError('zip_uncompressed_size_limit')
   for x in infos:
    if x.is_dir()or'/'in x.filename or'\\'in x.filename or x.filename in ['.','..']or'\0'in x.filename or stat.S_ISLNK(x.external_attr>>16):raise CheckError('unsafe_zip_member')
    if x.flag_bits&1:raise CheckError('encrypted_zip_unsupported')
    if x.file_size>LIMITS['max_member_bytes']:raise CheckError('zip_member_size_limit')
   members={x.filename:archive.read(x)for x in infos}
  result['summary']['archive_files']=len(members)
  extra=sorted(set(members)-{x['filename']for x in expected})
  for n in extra:
   error={'code':'extra_file','filename_sha256':sha(n.encode())}
   if a.include_values:error['filename']=n
   result['errors'].append(error)
  result['summary']['extra']=len(extra)
  decoder=subprocess.Popen(['node',str(Path(__file__).resolve().with_name('decode_qr.cjs'))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1)
  for source in expected:
   row={k:source[k]for k in ['row','source_record']};row.update(filename_sha256=sha(source['filename'].encode()),expected_sha256=sha(source['text'].encode()))
   if a.include_values:row.update(filename=source['filename'],expected=source['text'])
   png=members.get(source['filename'])
   if png is None:row['status']='missing_file';result['summary']['missing']+=1
   else:
    row['png_sha256']=sha(png)
    try:
     with Image.open(io.BytesIO(png))as im:
      if im.format!='PNG':raise ValueError()
      if im.width*im.height>LIMITS['max_pixels']:raise CheckError('image_pixel_limit')
      if getattr(im,'n_frames',1)!=1:raise ValueError()
      rgba=im.convert('RGBA');white=Image.new('RGBA',rgba.size,'white');white.alpha_composite(rgba);rgba=white.convert('RGBA')
      row.update(width=im.width,height=im.height);request={'width':im.width,'height':im.height,'rgba':base64.b64encode(rgba.tobytes()).decode()}
     decoder.stdin.write(json.dumps(request,separators=(',',':'))+'\n');decoder.stdin.flush();response=decoder.stdout.readline(262144)
     if not response.endswith('\n'):raise CheckError('decoder_unavailable')
     parsed=json.loads(response)
     if parsed.get('ok')is not True:raise CheckError('decoder_unavailable')
     decoded=parsed.get('data')
     if decoded is None:row['status']='undecodable_qr'
     elif not isinstance(decoded,str):raise CheckError('decoder_unavailable')
     else:
      row['decoded_sha256']=sha(decoded.encode('utf-8'));row['status']='matched'if decoded==source['text']else'payload_mismatch'
      if a.include_values:row['decoded']=decoded
    except CheckError:raise
    except TimeoutError:raise
    except BrokenPipeError:raise CheckError('decoder_unavailable')
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):row['status']='invalid_png'
   result['rows'].append(row)
   if row['status']=='matched':result['summary']['matched']+=1
   else:result['summary']['failed_rows']+=1
  result['pass']=not result['errors']and result['summary']['matched']==len(expected);exit_code=0 if result['pass']else 1
 except CheckError as e:result['errors'].append({'code':e.code});exit_code=2
 except (zipfile.BadZipFile,NotImplementedError):result['errors'].append({'code':'zip_crc_error'});exit_code=2
 except (ImportError,FileNotFoundError,BrokenPipeError):result['errors'].append({'code':'local_dependency_unavailable'});exit_code=2
 except (TimeoutError,subprocess.TimeoutExpired):result['errors'].append({'code':'deadline_exceeded'});exit_code=2
 except Exception:result['errors'].append({'code':'local_check_failed'});exit_code=2
 finally:
  if decoder:
   try:decoder.kill();decoder.communicate(timeout=2)
   except (OSError,ValueError,subprocess.TimeoutExpired):pass
 result['elapsed_seconds']=round(time.monotonic()-start,3);return result,exit_code
def main():
 os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',required=True);p.add_argument('--zip',required=True);p.add_argument('--report',required=True);p.add_argument('--text-column',default='text');p.add_argument('--name-column',default='name');p.add_argument('--include-values',action='store_true',help='Include source values and filenames only in the private local report.');a=p.parse_args()
 try:fd=os.open(a.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 except OSError:print(json.dumps({'pass':False,'error':'report_path_unavailable_or_exists'}));return 2
 def timeout(*_):raise TimeoutError()
 signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,LIMITS['deadline_seconds']);sys.addaudithook(no_network)
 result,code=inspect(a);signal.setitimer(signal.ITIMER_REAL,0)
 with os.fdopen(fd,'w',encoding='utf-8')as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps({'pass':result['pass'],'summary':result.get('summary'),'error_codes':[x['code']for x in result['errors']]}));return code
if __name__=='__main__':raise SystemExit(main())
