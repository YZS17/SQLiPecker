<?php
ob_start();
// 引入请求记录器
include("request_logger.php");

?>
<html>
<head>
</head>
<body bgcolor="#000000">
<font size="3" color="#FFFF00">
<div align="right">
<a style="font-size:.8em;color:#FFFF00" href='index.php'></br>HOME</a>
</div>
<?PHP

session_start();
//including the Mysql connect parameters.
include("../sql-connections/sql-connect.php");




function sqllogin(){

   $login_name = mysql_real_escape_string($_POST["login_user"]);
   $pass_code = mysql_real_escape_string($_POST["login_password"]);
   $sql = "SELECT * FROM members WHERE login_name='$login_name' and pass_code='$pass_code'";
//$sql = "SELECT COUNT(*) FROM members WHERE login_name='$login_name' and pass_code='$pass_code'";
   $res = mysql_query($sql) or die('You tried to be real smart, Try harder!!!! :( ');
   $row = mysql_fetch_row($res);
	//print_r($row) ;
   if ($row[1]) {
			return $row[1];
   } else {
      		return 0;
   }

}






$login = sqllogin();
if (!$login== 0) 
{
	$_SESSION["login_name"] = $login;
	setcookie("Auth", 1, time()+3600);  /* expire in 15 Minutes */
	header('Location: logged-in.php');
} 
else
{
?>
<tr><td colspan="2" style="text-align:center;"><br/><p style="color:#FF0000;">
<center>

</center>
</p></td></tr>
<?PHP
} 
?>






</body>
</html>
