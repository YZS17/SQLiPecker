<?php
session_start();
include("../sql-connections/sql-connect.php");
if (!isset($_SESSION['username']))
{
    header('Location: index.php');
    exit();
}

if (isset($_POST['submit']))
{
    # Validating the user input........
    $username= $_SESSION["username"];
    $curr_pass= mysql_real_escape_string($_POST['current_password']);
    $pass= mysql_real_escape_string($_POST['password']);
    $re_pass= mysql_real_escape_string($_POST['re_password']);

    if($pass==$re_pass)
    {
        $sql = "UPDATE users SET PASSWORD='$pass' where username='$username' and password='$curr_pass' ";
        $res = mysql_query($sql) or die('You tried to be smart, Try harder!!!! :( ');
        $row = mysql_affected_rows();
        echo '<font size="3" color="#FFFF00">';
        echo '<center>';
        if($row==1)
        {
            echo "Password successfully updated";
        }
        else
        {
            header('Location: failed.php');
        }
        echo '</center></font>';
    }
}
?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html>
<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8" /><title>Home</title></head>
<body bgcolor="#000000">
<div style=" margin-top:70px;color:#FFF; font-size:23px; text-align:center">
<font size="3" color="#FFFF00">
Hello, <?php echo $_SESSION['username']; ?>&nbsp;&nbsp;
<a href="index.php" style="color:#FF9900">Logout</a>
<form method="post" action="pass_change.php">
    <div style=" margin-top:40px;color:#FFF; font-size:18px; text-align:center">
        <label>Current Password&nbsp;:</label><input type="password" name="current_password" size="30"><br>
        <label>New Password&nbsp;&nbsp;&nbsp;&nbsp;:</label><input type="password" name="password" size="30"><br>
        <label>Re-type Password&nbsp;:</label><input type="password" name="re_password" size="30"><br>
        <button type="submit" name="submit" value="Reset">Submit</button>
    </div>
</form>
</body>
</html>
