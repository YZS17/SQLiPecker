from tasks.waf_json_read import waf_json_read, waf_name_list
#from waf_json_read import waf_json_read, waf_name_list

def get_waf_classification():
    waf_classification=[]
    name_list = waf_name_list()
    for waf in name_list:
        waf_classification.append({'name':waf,'target':[],'object':[]})
    all_list = ['apostrophemask','apostrophenullencode','base64encode','between','chardoubleencode','charencode','charunicodeencode','charunicodeescape','commentbeforeparentheses','decentities','equaltolike','escapequotes','greatest','hexentities','htmlencode','informationschemacomment','lowercase','multiplespaces','nonrecursivereplacement','overlongutf8','overlongutf8more','percentage','randomcase','randomcomments','securesphere','space2comment','space2morecomment','space2plus','space2randomblank','symboliclogical','unionalltounion','unmagicquotes','uppercase','varnish','xforwardedfor','luanginx']
    mysql_list = ['binary','bluecoat','commalesslimit','commalessmid','concat2concatws','equaltorlike','halfversionedmorekeywords','hex2char','ifnull2ifisnull','modsecurityversioned','modsecurityzeroversioned','space2hash','space2morehash','space2mssqlhash','space2mysqlblank','space2mysqldash','versionedkeywords','versionedmorekeywords','0eunion','if2case','ifnull2casewhenisnull','least','misunion','ord2ascii','schemasplit','scientific','sleep2getlock']
    mssql_list = ['space2mssqlhash','space2mysqldash','sp_password','space2dash','0eunion']
    sqlite_list= ['ifnull2ifisnull','space2dash','if2case','ifnull2casewhenisnull']
    sql_server_list = ['plus2concat','plus2fnconcat','space2mssqlblank']
    oracle_list = ['dunion','least']
    sap_maxdb_list = ['ifnull2ifisnull','if2case','ifnull2casewhenisnull']
    postgresql_list = ['least','substring2leftright']
    SGOS_list = ['bluecoat' ]
    Access_list = ['appendnullbyte']
    target_dict_list = [{'list':all_list,'value':'[ALL]'},{'list':mysql_list,'value':'[MYSQL]'},{'list':mssql_list,'value':'[MSSQL]'},{'list':sqlite_list,'value':'[SQLite]'},{'list':sql_server_list,'value':'[SQL server]'},{'list':oracle_list,'value':'[Oracle]'},{'list':sap_maxdb_list,'value':'[SAP maxdb]'},{'list':postgresql_list,'value':'[PostgreSQL]'},{'list':SGOS_list,'value':'[SGOS]'},{'list':Access_list,'value':'[Access]'}]
    for target_dict in target_dict_list:
        for name in target_dict['list']:
            for i in range(len(waf_classification)):
                if waf_classification[i]['name'] == name:
                    waf_classification[i]['target'].append(target_dict['value'])
    
    encode_list = ['base64encode','charencode','chardoubleencode','charunicodeencode','charunicodeescape','htmlencode','decentities','hexentities']
    space_list = ['overlongutf8more','overlongutf8','space2comment','space2morecomment','space2mssqlblank','space2mssqlhash','space2mysqlblank','space2mysqldash','space2plus','space2randomblank','space2hash','space2morehash','space2dash']
    union_list = ['0eunion','dunion','misunion','unionalltounion']
    quote_list = ['apostrophemask','apostrophenullencode','escapequotes','unmagicquotes']
    andor_list = ['symboliclogical']
    word_list  = ['percentage','randomcase','randomcomments','multiplespaces','halfversionedmorekeywords ','versionedkeywords ','versionedmorekeywords ','commentbeforeparentheses']
    Object_dict_list = [{'list':encode_list,'value':'ENCODE'},{'list':space_list,'value':'SPACE'},{'list':union_list,'value':'UNION'},{'list':quote_list,'value':'QUOTES'},{'list':andor_list,'value':'ANDOR'},{'list':word_list,'value':'WORD'}]
    for object_dict in Object_dict_list:
        for name in object_dict['list']:
            for i in range(len(waf_classification)):
                if waf_classification[i]['name'] == name:
                    waf_classification[i]['object'].append(object_dict['value'])

    return waf_classification
#    print(waf_classification)

if __name__ == "__main__":
    get_waf_classification()
                    
