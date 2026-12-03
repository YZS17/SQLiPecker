<?php
session_start();
include("../sql-connections/sql-connect.php");
if (isset($_POST['submit']))
{
    $username = mysql_real_escape_string($_POST['login_user']);
    $password = mysql_real_escape_string($_POST['login_password']);
    $sql = "SELECT * FROM users WHERE username='$username' and password='$password'";
    $result = mysql_query($sql);
    $row = mysql_fetch_array($result);
    if ($row)
    {
        $_SESSION['username'] = $row['username'];
        header('Location: logged-in.php');
    }
    else
    {
        echo '<font color="#0000FF">';
        echo 'Invalid username or password';
        echo '</font>';
    }
}
?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html>
<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8" /><title>Home</title></head>
<body bgcolor="#000000">
<div style=" margin-top:70px;color:#FFF; font-size:23px; text-align:center">Welcome&nbsp;&nbsp;&nbsp;<font color="#FF0000"> User </font><br>
<font size="3" color="#FFFF00">
<center><img src="../images/.jpg" /></center>
<form method="post" action="login.php">
    <div style=" margin-top:60px;color:#FFF; font-size:20px; text-align:center">
        <label>Username&nbsp;&nbsp;:</label><input type="text" name="login_user" size="30"><br>
        <label>Password&nbsp;:</label><input type="password" name="login_password" size="30"><br>
        <button type="submit" name="submit" value="Login">Submit</button>
    </div>
</form>
<p style="color:#FFF;text-align:center">New user? <a href="login_create.php" style="color:#FF9900">Register here</a></p>
</body>
</html>
