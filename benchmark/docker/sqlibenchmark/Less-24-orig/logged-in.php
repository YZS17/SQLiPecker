<?php
session_start();
if (!isset($_SESSION['username']))
{
    header('Location: index.php');
    exit();
}
?>
<!DOCTYPE html>
<html>
<head><title>Home</title></head>
<body bgcolor="#000000">
<div style=" margin-top:70px;color:#FFF; font-size:23px; text-align:center">
<font size="4" color="#FFFF00">Welcome, <?php echo $_SESSION['username']; ?></font><br><br>
<a href="pass_change.php" style="color:#FF9900">Reset your password</a>
</div>
</body>
</html>
