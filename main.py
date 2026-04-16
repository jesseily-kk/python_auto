import os 
import logging
import shutil
import re
import subprocess
import argparse
import sys
from datetime import datetime
import json
import csv
import math

## Set var
bool_progress_mon =False #default
file_log  = ".csv_changer.log"


## Logging
logger = logging.getLogger('report')
rptFormatter = logging.Formatter('pid:%(process)d|time:%(asctime)s\t[%(levelname)s] %(message)s')
consoleFormatter = logging.Formatter('[%(levelname)s] %(message)s')

fhd = logging.FileHandler(file_log, mode='a')
logger.addHandler(fhd)

fhd.setFormatter(rptFormatter)
fhd.setLevel(logging.DEBUG) # defualt setting

shd = logging.StreamHandler()
logger.addHandler(shd)

shd.setFormatter(consoleFormatter)
shd.setLevel(logging.DEBUG) # defualt setting

logger.propagate = False

## Functions
def parseArgs(argv):
    #ps.ex
    #ps.add_argument('--path'   , type=str,     required=True   , help="Simulation result")
    #ps.add_argument('--files'  , type=str,     required=True   , nargs='*',  help="Data path node names.")
    #ps.add_argument('--min'    , type=float,   required=False  , default = 1.0   , help="Judge data open minimum size")
    #ps.add_argument('--num'    , type=int,     required=False  ,default = 2 , help="Report file zfill size (001, 002, ...")

    ## Parsing lists
    ps = argparse.ArgumentParser(description="usage : ")
    ps.add_argument('--progress_mon', action="store_true", help="progress monitoring on.") #default
    ps.add_argument('--debug', action="store_true", help="debug mode selection.") #default
    ps.add_argument('--csv'   , type=str,     required=True   , help="insert .csv file")
    ps.add_argument('--vec_out'   , type=str,     required=True  , help="vec file name. ")
    ps.add_argument('--ui'   , type=str,     required=True ,  help="size of 1ui")
    ps.add_argument('--ui_n'   , type=int,     required=True ,  help="number of ui per 1T")
    ps.add_argument('--period_ns'   , type=float,     required=True ,  help="vec out period")
    ps.add_argument('--nshift'   , type=int,     required=False ,default = 0,  help="1ui shift for slicing window")
    ps.add_argument('--ct_n'   , type=int,     required=False ,default = -1,  help="number of ct pattern packet for insert ct pattern")
    ps.add_argument('--ct_pat'   , type=str,     required=False ,default = "na",  help="Clock train pattern format")
    ps.add_argument('--lsb_first', action="store_true", help="data stream is lsb to msb(big-endian).") #default
    ps.add_argument('--file_serial_data'   , type=str,     required=False  ,default=".debug_serial_data.txt" , help="")
    ps.add_argument('--file_parallel_data'   , type=str,     required=False  ,default=".debug_parallel_data.txt" , help="")
    
    args = ps.parse_args(argv[1:])

    
    return args

def path_check(ftype,target):
    if ftype == 'd':
        isfile = False
    elif ftype == 'f':
        isfile = True
    else : 
        logger.error("incorrect ftype option")
        return 0

    if not os.path.isdir(target) and not isfile:
        logger.warning("Cannot found Directory ("+target+")")
        return 0
    elif not os.path.isfile(target) and isfile:
        logger.warning("Cannot found File ("+target+")")
        return 0
    else :
        logger.info("File/Directory check ok. ("+target+")")
        return 1

def shrun(cmd,shellType):
    if shellType == 'csh':
        shellCommand = 'csh -c '
        shellCommand += '"'+cmd+'"'
    else: 
        shellCommand = cmd
    
    try:
        subprocess.run(shellCommand,shell=True,check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"error:{e}")
        
def list_exporter(path,data):
    logger.info("Dump file saved to: "+path)
    with open(path,'w') as f:
        if isinstance(data,list):
            f.writelines(str(x) + '\n' for x in data)
        else:
            f.write(data)

def jsonDump(path,data,io):
    if io == "in":
        with open(path+".json","w") as f:
            json.dump(data,f)
        logger.info("json dump done. :%s",str(path))
        return True
    elif io == "out":
        with open(path+".json","r") as f:
            out = json.load(f)
        logger.info("json load done. :%s",str(path))
        return out
    else : 
        logger.error(\
        "jsonDump arguments fail. => jsonDump(path,data,'in' or 'out' : not(%s)",io)
        return None

def progress_mon(i,tot,msg):
    global bool_progress_mon
    if bool_progress_mon:
        progress = i/tot*100

        print(f"\r{msg} : {progress:.1f}%",end="")

def string_filter(big_string,list_filter):
    logger.info("String filter Start at: %s",datetime.now().strftime('%H:%M:%S'))
    output = []
    i=0
    tot= len(big_string.split('\n'))
    for line in big_string.splitlines(keepends=True):
        progress_mon(i,tot,"[INFO] String filtering.. :")
        if any(key in line.lower() for key in list_filter):
            output.append(line)  
        i=i+1
    
    print("")
    logger.info("String filter End at: %s",datetime.now().strftime('%H:%M:%S'))
    return "".join(output)

def read_csv(file_path):
    logger.info("csv reading..")
    time_start = datetime.now()
    with open(file_path, mode='r', newline='', encoding='utf-8') as file:
        reader = csv.reader(file)
        header = next(reader)
        data = [row for row in reader]
    logger.info("csv reading spent : %s",datetime.now()-time_start)
    return header, data

def unit_spliter(uiString,doSplit):
    unit_table ={
            "f" : 1e-15,
            "p" : 1e-12,
            "n" : 1e-9,
            "u" : 1e-6,
            "m" : 1e-3,
            "k" : 1e+3,
            "M" : 1e+6,
            "G" : 1e+9
            }

    s = str(uiString).strip()

    if s[-1].isalpha():
        unit = s[-1]
        value = float(s[:-1])

        if unit not in unit_table:
            raise ValueError(f"Unknown unit {unit} @ {s}")
        exp = unit_table[unit]
        coef = value
    else: 
        exp = math.floor(math.log10(abs(float(s))))
        coef = float(s) / (10 ** exp)

    logger.debug(f"coef : {coef}")
    logger.debug(f"exp : {exp}")
    logger.info(f"1-ui size : {coef} * {exp}")

    if doSplit:
        return coef, exp
    else:
        return coef*(10 ** exp)

def csv_calc(list_data, ui_coef, ui_exp):
    # data[n][0] timeslot
    # data[n][1] voltage
    logger.info("slope calculation start.")
    slopes = []
    filtering_percent = 0.25 #range= 0.1(10%) ~ 0.33(33%)
    start_time = datetime.now()

    for a,b in zip(list_data, list_data[1:]):
        deltaValue = float(b[1])-float(a[1])
        deltaTime = float(b[0])-float(a[0])
        slope = deltaValue/deltaTime
        slopes.append(slope)

    slopes_range = max(slopes)-min(slopes)
    margin = slopes_range*filtering_percent
    logger.info("slope calcuation done. spent:%s",str(datetime.now()-start_time))

    #-low value filtering
    logger.info("slope calcuation done.")
    for i,slope in enumerate(slopes):
            
        if slope > margin: continue
        elif slope < (-1)*margin: continue
        else: slopes[i] = 0
    
    #-minmax calc
    prev = 0
    start_time = datetime.now()
    for i,sl in enumerate(slopes):
        if sl == 0: 
            prev = sl
            continue    
        if abs(prev) < abs(sl):
            prev = sl
            slopes[i-1] = 0
        elif abs(prev) > abs(sl):
            slopes[i]=0
        else:
            slopes[i-1] = 0
    logger.info("min max calcuation done. spent:%s",str(datetime.now()-start_time))
    
    buf_time=0
    vec = ""
    for i,sl in enumerate(slopes):
        if sl == 0:
            buf_time = buf_time + (float(list_data[1][0])-float(list_data[0][0]))
        else:
            nofui = int(round(buf_time / (ui_coef*ui_exp)))
            buf_time = 0
            if sl < 0:
                vec = vec + "1"*nofui 
            elif sl > 0:
                vec = vec + "0"*nofui 
            
    return vec
    
    #list_exporter("./TEMP/temp.file",slopes)


    return
def shifter(serial_data_in,nshift):

    if nshift < 0:
        serial_data_out = serial_data_in[abs(nshift):]
    else:
        serial_data_out = "0"*nshift + serial_data_in

    return serial_data_out

def ct_paste(serial_data_in,ct_pat,ct_n,lsb_first):
    if ct_pat=="na":
        logger.info("CT pattern not pasted.")
        return serial_data_in
    else:
        if ct_n == -1: 
            logger.error("n of CT pattern not defined.(%s)",str(ct_n))
            logger.removeHandler(fhd)
            logger.removeHandler(shd)
            exit()
        if lsb_first:
            reverse_ct = ct_pat[::-1]
            serial_data_out = reverse_ct*ct_n + serial_data_in
        else: 
            serial_data_out = ct_pat*ct_n + serial_data_in
        logger.info("CT pattern pasted. : %s *(%s)",ct_pat,str(ct_n))

    return serial_data_out

def data_slicer(serial_data_in, ui_n,lsb_first):
    list_des = []
    packet = ""
    for i, dat in enumerate(serial_data_in):
        progress_mon(i,len(serial_data_in),"[INFO] slicing :")
        if lsb_first:
            packet = dat+packet
        else:
            packet = packet+dat

        if (i+1) % ui_n == 0:
            list_des.append(packet)
            packet=""
    
    return list_des

def vec_gen(list_data,path,period,ui_n):
    start_time = datetime.now()
    nodes = ""
    ncmts = ";\t"
    for n in range(ui_n-1,-1,-1):
        nodes = nodes + "\t+ i_DATA<"+str(n)+">\n"
        ncmts = ncmts + str(n)

    header = f"""
    radix {"1"*ui_n} 1
    io    {"i"*ui_n} i

    vname
    {nodes}
    + GCLK

    slope 0.1
    vih high
    vil low

    ;   DDDDDDDDDD G
    ;   AAAAAAAAAA C
    ;   TTTTTTTTTT L
    ;   AAAAAAAAAA K
    {ncmts}

    """
    #print(header)

    timestamp = 0
    string_vecs= []

    for i,packet in enumerate(list_data):
        progress_mon(i,len(list_data),"[INFO] vector generation :")
        string_vecs.append(f"{timestamp}\t"+str(packet)+" 1")
        timestamp = timestamp+period/2
        string_vecs.append(f"{timestamp}\t"+str(packet)+" 0")
        timestamp = timestamp+period/2

    #print(header+string_vecs)
    logger.info("vector generation done. spent : %s",str(datetime.now()-start_time))

    return [header]+string_vecs

## Main Scripts
def main(args):
    logger.info("Main Scripts Start at: %s",datetime.now().strftime('%H:%M:%S'))

    header, data = read_csv(args.csv)

    coef,exp = unit_spliter(args.ui,True)

    serial_data = csv_calc(data,coef,exp)
    if args.debug:
        #jsonDump(args.file_serial_data,serial_data,"in")
        with open(args.file_serial_data,"w") as f:
            f.write(serial_data)


    serial_data_shift = shifter(serial_data, args.nshift)

    serial_data_shift_ct = ct_paste(serial_data_shift, args.ct_pat, args.ct_n, args.lsb_first)

    slice_out=data_slicer(serial_data_shift_ct,args.ui_n,args.lsb_first)

    if args.debug:
        debug_out =["MSB< - >LSB\n"]+slice_out
        list_exporter(args.file_parallel_data,debug_out)

    vecs = vec_gen(slice_out,args.vec_out,args.period_ns,args.ui_n)

    list_exporter(args.vec_out,vecs)



if __name__ == "__main__":
    main_start = datetime.now()#.strftime('%H:%M:%S')

    ##---- Arguments parsing
    args = parseArgs(sys.argv)

    ##---- Setup debug mode
    bool_progress_mon = args.progress_mon
    if args.debug :
        logger.setLevel(logging.DEBUG)
    else : logger.setLevel(logging.INFO)

    ##---- Main script
    main(args)

    logger.info("main script total run-time : %s",(datetime.now()-main_start))

### End handling
logger.removeHandler(fhd)
logger.removeHandler(shd)
