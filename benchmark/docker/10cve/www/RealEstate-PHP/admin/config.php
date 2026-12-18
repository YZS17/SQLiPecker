<?php

	$con = mysqli_connect("localhost","realestatephp","123456","realestatephp");
	if (mysqli_connect_errno())
	{
		echo "Failed to connect to MySQL: " . mysqli_connect_error();
	}
	
?>
