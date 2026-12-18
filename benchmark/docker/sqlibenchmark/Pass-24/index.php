<?php
// 引入请求记录器
include("request_logger.php");

?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
<title>Home</title>
</head>

<body bgcolor="#000000">
<p style="margin-top:20px;text-align:center;color:#999">Provide item as parameter to load the record.</p>
<div style=" margin-top:70px;color:#FFF; font-size:23px; text-align:center">Welcome&nbsp;&nbsp;&nbsp;<font color="#FF0000"> User </font><br>
<font size="3" color="#FFFF00">


<?php
//including the Mysql connect parameters.
include("../sql-connections/sql-connect.php");

// take the variables
if(isset($_GET['item']))
{
$id=$_GET['item'];

//filter the comments out so as to comments should not work
$reg = "/#/";
$reg1 = "/--/";
$reg2 = "/[\/\*]/";
$replace = "";
$id = preg_replace($reg, $replace, $id);
$id = preg_replace($reg1, $replace, $id);
$id = preg_replace($reg2, $replace, $id);
//logging the connection parameters to a file for analysis.
$fp=fopen('result.txt','a');
fwrite($fp,'ID:'.$id."\n");
fclose($fp);

// connectivity


$sql="SELECT mailbox FROM contacts WHERE id='$id' LIMIT 0,1";
$result=mysql_query($sql);
$row = mysql_fetch_array($result);

	if($row)
	{
  	echo '<font color= "#0000ff">';
	echo 'Result:'. $row['mailbox'];
	echo "</font>";
  	}
	else
	{
	echo '<font color= "#FFFF00">';
	print_r(mysql_error());
	echo "</font>";
	}
}
	else { echo "Provide item as parameter to load the record.";}

?>
</font> </div></br></br></br><center>
</center>
</body>
</html>
