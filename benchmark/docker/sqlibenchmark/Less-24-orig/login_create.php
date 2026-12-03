<?php
session_start();
include("../sql-connections/sql-connect.php");
if (isset($_POST['submit']))
{
    $uname = mysql_real_escape_string($_POST['username']);
    $pass1 = mysql_real_escape_string($_POST['password']);
    $pass2 = mysql_real_escape_string($_POST['re_password']);
    if ($pass1 == $pass2)
    {
        $insert = "INSERT into users (username, password) values('$uname', '$pass1')";
        mysql_query($insert);
        echo '<font color="#00FF00">User created. Please login.</font>';
    }
    else
    {
        echo '<font color="#FF0000">Passwords do not match.</font>';
    }
}
?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html>
<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8" /><title>Home</title></head>
<body bgcolor="#000000">
<div style=" margin-top:70px;color:#FFF; font-size:23px; text-align:center">New User Register<br>
<font size="3" color="#FFFF00">
<form method="post" action="login_create.php">
    <div style=" margin-top:40px;color:#FFF; font-size:18px; text-align:center">
        <label>Username&nbsp;&nbsp;:</label><input type="text" name="username" size="30"><br>
        <label>Password&nbsp;:</label><input type="password" name="password" size="30"><br>
        <label>Re-type&nbsp;&nbsp;&nbsp;:</label><input type="password" name="re_password" size="30"><br>
        <button type="submit" name="submit" value="Register">Submit</button>
    </div>
</form>
<p style="color:#FFF;text-align:center"><a href="index.php" style="color:#FF9900">Back to login</a></p>
</body>
</html>
