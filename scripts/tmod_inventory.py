#!/usr/bin/env python3
"""Read-only .tmod member inventory from tML v2026.10.3.1 TmodFile.cs format."""
import hashlib,io,json,os,stat,struct,zlib
from pathlib import Path,PurePosixPath

AUTHOR_FORMAT_SHA='e8a6811e96812c313e2e8cf71efaed7aeb36645424804062e8ce42c4aff8548d'
TEXT_SUFFIXES={'.hjson','.json','.lang','.txt','.cs','.xml','.yaml','.yml','.csv','.tsv','.config'}
def need(ok,message):
    if not ok:raise ValueError(message)

class Reader:
    def __init__(self,stream):self.stream=stream
    def take(self,n):
        need(n>=0,'negative_read')
        data=self.stream.read(n);need(len(data)==n,'truncated');return data
    def i32(self):return struct.unpack('<i',self.take(4))[0]
    def string(self):
        size=0
        for index in range(5):
            byte=self.take(1)[0];size|=(byte&127)<<(index*7)
            if not byte&128:break
        else:raise ValueError('invalid_string_length')
        need(size<=1024**2,'string_size_limit')
        return self.take(size).decode('utf-8')

def info_properties(raw):
    r=Reader(io.BytesIO(raw));props={}
    lists={'dllReferences','modReferences','weakReferences','sortAfter','sortBefore'}
    strings={'author','version','displayName','homepage','description','eacPath','buildVersion','modSource'}
    flags={'noCompile','!playableOnPreview','translationMod','libraryMod','!hideCode','!hideResources','includeSource'}
    for unused in range(128):
        tag=r.string()
        if not tag:
            need(r.stream.tell()==len(raw),'info_trailing_data');return props
        need(tag not in props,'duplicate_info_tag')
        if tag in lists:
            values=[]
            for _ in range(2048):
                value=r.string()
                if not value:break
                values.append(value)
            else:raise ValueError('info_list_limit')
            props[tag]=values
        elif tag in strings:props[tag]=r.string()
        elif tag in flags:props[tag]=True
        elif tag=='side':props[tag]=r.take(1)[0]
        else:raise ValueError('unknown_info_tag:'+tag)
    raise ValueError('info_tag_limit')

def parse_header(stream,size):
    r=Reader(stream);need(r.take(4)==b'TMOD','magic')
    tml=r.string();need(tuple(int(x) for x in tml.split('.'))>=(0,11),'legacy_format')
    content_hash=r.take(20);signature=r.take(256);length=r.i32();start=stream.tell()
    need(length==size-start and length>=0,'content_length')
    name,version=r.string(),r.string()
    count=r.i32();need(0<count<=100000,'member_count')
    files=[];seen=set();offset=0
    for _ in range(count):
        filename=r.string();path=PurePosixPath(filename);length=r.i32();compressed=r.i32()
        need(filename and not path.is_absolute() and '..' not in path.parts
             and path.as_posix()==filename and '\\' not in filename and ':' not in filename
             and all(32<=ord(c)!=127 for c in filename),'member_path')
        need(filename.casefold() not in seen,'duplicate_member');seen.add(filename.casefold())
        need(0<=compressed<=length<=512*1024**2,'member_size')
        files.append({'path':filename,'bytes':length,'stored_bytes':compressed,'relative_offset':offset})
        offset+=compressed
    data_start=stream.tell();need(data_start+offset==size,'member_offsets')
    return {'name':name,'version':version,'tml_build':tml,'members':files,
            'content_hash_start':start,'content_sha1':content_hash.hex(),
            'signature_present':any(signature),'data_start':data_start}

def scan(path,expected_sha256,extract_root=None):
    path=Path(path);need(path.resolve(strict=True)==path,'archive_alias')
    need(len(expected_sha256)==64 and all(c in '0123456789abcdef' for c in expected_sha256),'expected_sha256_format')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=1024**3,'archive_size_or_links')
        header=parse_header(stream,before.st_size)
        stream.seek(0);sha256=hashlib.file_digest(stream,'sha256').hexdigest()
        need(sha256==expected_sha256,'archive_sha256')
        stream.seek(header['content_hash_start'])
        need(hashlib.file_digest(stream,'sha1').hexdigest()==header['content_sha1'],'content_sha1')
        out=Path(extract_root) if extract_root is not None else None
        if out is not None:
            need(out.is_absolute() and out.resolve(strict=False)==out,'extract_root_alias')
            need(out.parent.is_dir() and out.parent.resolve(strict=True)==out.parent,'extract_parent_missing_or_alias')
            need(not out.exists(),'extract_root_exists');out.mkdir(mode=0o700)
            need(out.resolve()==out,'extract_root_alias')
        props=None;results=[]
        for entry in header['members']:
            stream.seek(header['data_start']+entry['relative_offset'])
            remaining=entry['stored_bytes'];written=0;digest=hashlib.sha256()
            decoder=zlib.decompressobj(-15) if entry['stored_bytes']!=entry['bytes'] else None
            wanted=entry['path']=='Info' or PurePosixPath(entry['path']).suffix.lower() in TEXT_SUFFIXES
            collected=bytearray() if wanted else None
            need(not wanted or entry['bytes']<=16*1024**2,'text_size_limit')
            while remaining:
                chunk=stream.read(min(1024**2,remaining));need(chunk,'member_truncated');remaining-=len(chunk)
                block=decoder.decompress(chunk,entry['bytes']-written+1) if decoder else chunk
                written+=len(block);need(written<=entry['bytes'],'member_expansion')
                digest.update(block)
                if collected is not None:collected.extend(block)
            if decoder:
                block=decoder.flush();written+=len(block);need(written<=entry['bytes'],'member_expansion')
                digest.update(block)
                if collected is not None:collected.extend(block)
                need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,'deflate_trailing_data')
            need(written==entry['bytes'],'member_decoded_size')
            row={k:entry[k] for k in ['path','bytes','stored_bytes']};row['sha256']=digest.hexdigest()
            if entry['path']=='Info':props=info_properties(bytes(collected))
            if out is not None and collected is not None:
                target=out/entry['path'];target.parent.mkdir(parents=True,exist_ok=True)
                need(target.parent.resolve()==target.parent,'extract_parent_alias')
                with target.open('xb') as f:f.write(collected)
                row['extracted']=True
            results.append(row)
        after=os.fstat(stream.fileno())
        need(props is not None,'missing_info_member')
        fields=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
        need(fields(before)==fields(after)==fields(path.lstat()),'archive_changed')
    return {'archive':str(path),'sha256':sha256,'archive_bytes':before.st_size,
            'name':header['name'],'version':header['version'],'tml_build':header['tml_build'],
            'content_sha1_verified':True,'signature_present':header['signature_present'],
            'signature_cryptographically_verified':False,'properties':props,'members':results,
            'source_format_sha256':AUTHOR_FORMAT_SHA,'game_or_mod_code_executed':False}
